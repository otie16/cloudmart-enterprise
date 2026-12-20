import os, json, uuid
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Numeric, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
import pika
from prometheus_fastapi_instrumentator import Instrumentator

engine=create_engine(os.environ["DATABASE_URL"],pool_pre_ping=True)
Session=sessionmaker(bind=engine)
class Base(DeclarativeBase):pass
class Payment(Base):
    __tablename__="payments"
    id:Mapped[int]=mapped_column(primary_key=True)
    payment_ref:Mapped[str]=mapped_column(String(64),unique=True,index=True)
    order_id:Mapped[int]=mapped_column(index=True)
    amount:Mapped[float]=mapped_column(Numeric(12,2))
    status:Mapped[str]=mapped_column(String(30),default="succeeded")
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class PaymentIn(BaseModel):
    order_id:int=Field(gt=0)
    amount:float=Field(gt=0)
app=FastAPI(title="CloudMart Payment Service",version="1.0.0")
Instrumentator().instrument(app).expose(app)
@app.on_event("startup")
def startup():Base.metadata.create_all(engine)
@app.get("/health/live")
def live():return {"status":"alive","service":"payment-service"}
@app.get("/health/ready")
def ready():
    try:
        with engine.connect() as c:c.exec_driver_sql("SELECT 1")
        return {"status":"ready"}
    except Exception:raise HTTPException(503,"database unavailable")
def publish_event(payload):
    params=pika.URLParameters(os.getenv("RABBITMQ_URL","amqp://guest:guest@localhost:5672/"))
    params.socket_timeout=3
    connection=pika.BlockingConnection(params)
    channel=connection.channel()
    channel.exchange_declare(exchange="cloudmart.events",exchange_type="topic",durable=True)
    channel.basic_publish(exchange="cloudmart.events",routing_key="payment.processed",body=json.dumps(payload),properties=pika.BasicProperties(delivery_mode=2,content_type="application/json"))
    connection.close()
@app.post("/payments",status_code=201)
def create_payment(data:PaymentIn):
    ref="pay_"+uuid.uuid4().hex
    with Session() as db:
        payment=Payment(payment_ref=ref,order_id=data.order_id,amount=data.amount,status="succeeded")
        db.add(payment);db.commit();db.refresh(payment)
        result={"id":payment.id,"payment_ref":ref,"order_id":data.order_id,"amount":float(payment.amount),"status":payment.status}
    try:publish_event(result)
    except Exception:
        # Payment persistence succeeds even if broker is temporarily unavailable.
        # A production implementation uses an outbox table + relay for guaranteed delivery.
        pass
    return result
@app.get("/payments/{payment_ref}")
def get_payment(payment_ref:str):
    with Session() as db:
        p=db.scalar(select(Payment).where(Payment.payment_ref==payment_ref))
        if not p:raise HTTPException(404,"Payment not found")
        return {"id":p.id,"payment_ref":p.payment_ref,"order_id":p.order_id,"amount":float(p.amount),"status":p.status}
