import os
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Numeric, Integer, DateTime, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
import jwt
import httpx
from prometheus_fastapi_instrumentator import Instrumentator

engine=create_engine(os.environ["DATABASE_URL"],pool_pre_ping=True)
Session=sessionmaker(bind=engine)
JWT_SECRET=os.environ["JWT_SECRET"]
ALGORITHM = "HS256"
PRODUCT_URL=os.getenv("PRODUCT_SERVICE_URL","http://product-service:8000")
PAYMENT_URL=os.getenv("PAYMENT_SERVICE_URL","http://payment-service:8000")
class Base(DeclarativeBase):pass
class Order(Base):
    __tablename__="orders"
    id:Mapped[int]=mapped_column(primary_key=True)
    user_id:Mapped[int]=mapped_column(index=True)
    items:Mapped[list]=mapped_column(JSON)
    total:Mapped[float]=mapped_column(Numeric(12,2))
    status:Mapped[str]=mapped_column(String(30),default="pending")
    payment_ref:Mapped[str|None]=mapped_column(String(64),nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class ItemIn(BaseModel):
    product_id:int=Field(gt=0)
    quantity:int=Field(gt=0,le=50)
class OrderIn(BaseModel):
    items:list[ItemIn]=Field(min_length=1)
app=FastAPI(title="CloudMart Order Service",version="1.0.0")
Instrumentator().instrument(app).expose(app)
@app.on_event("startup")
def startup():Base.metadata.create_all(engine)
@app.get("/health/live")
def live():return {"status":"alive","service":"order-service"}
@app.get("/health/ready")
def ready():
    try:
        with engine.connect() as c:c.exec_driver_sql("SELECT 1")
        return {"status":"ready"}
    except Exception:raise HTTPException(503,"database unavailable")
def authenticated_user(authorization):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer token required")

    try:
        claims = jwt.decode(
            authorization.split(" ", 1)[1],
            JWT_SECRET,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]}
        )
        return int(claims["sub"])

    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
@app.post("/orders",status_code=201)
def create_order(data:OrderIn,authorization:str|None=Header(default=None)):
    user_id=authenticated_user(authorization)
    total=0.0;line_items=[]
    with httpx.Client(timeout=5) as client:
        for item in data.items:
            response=client.get(f"{PRODUCT_URL}/products/{item.product_id}")
            if response.status_code==404:raise HTTPException(404,f"Product {item.product_id} not found")
            if response.status_code>=400:raise HTTPException(503,"Product service unavailable")
            product=response.json()
            if product["stock"]<item.quantity:raise HTTPException(409,f"Insufficient stock for {product['name']}")
            line_total=round(product["price"]*item.quantity,2);total+=line_total
            line_items.append({"product_id":product["id"],"name":product["name"],"quantity":item.quantity,"unit_price":product["price"],"line_total":line_total})
    with Session() as db:
        order=Order(user_id=user_id,items=line_items,total=total,status="pending")
        db.add(order);db.commit();db.refresh(order)
        order_id=order.id
    try:
        with httpx.Client(timeout=8) as client:
            payment=client.post(f"{PAYMENT_URL}/payments",json={"order_id":order_id,"amount":total})
            payment.raise_for_status()
            payment_data=payment.json()
        with Session() as db:
            order=db.get(Order,order_id);order.status="paid";order.payment_ref=payment_data["payment_ref"];db.commit()
    except Exception:
        # Keep order pending for retry/reconciliation; don't claim payment succeeded.
        payment_data=None
    return {"id":order_id,"user_id":user_id,"items":line_items,"total":round(total,2),"status":"paid" if payment_data else "pending","payment":payment_data}
@app.get("/orders")
def list_orders(authorization:str|None=Header(default=None)):
    user_id=authenticated_user(authorization)
    with Session() as db:
        rows=db.query(Order).filter(Order.user_id==user_id).order_by(Order.id.desc()).all()
        return [{"id":o.id,"items":o.items,"total":float(o.total),"status":o.status,"payment_ref":o.payment_ref} for o in rows]
