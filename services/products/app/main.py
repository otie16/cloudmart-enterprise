import os, json
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Numeric, Integer, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from redis import Redis
from prometheus_fastapi_instrumentator import Instrumentator

engine=create_engine(os.environ["DATABASE_URL"],pool_pre_ping=True)
Session=sessionmaker(bind=engine)
redis=Redis.from_url(os.getenv("REDIS_URL","redis://localhost:6379/0"),decode_responses=True,socket_connect_timeout=2)
class Base(DeclarativeBase): pass
class Product(Base):
    __tablename__="products"
    id:Mapped[int]=mapped_column(primary_key=True)
    name:Mapped[str]=mapped_column(String(180),index=True)
    description:Mapped[str]=mapped_column(String(1000),default="")
    price:Mapped[float]=mapped_column(Numeric(12,2))
    stock:Mapped[int]=mapped_column(Integer,default=0)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class ProductIn(BaseModel):
    name:str=Field(min_length=2,max_length=180)
    description:str=""
    price:float=Field(gt=0)
    stock:int=Field(ge=0)
app=FastAPI(title="CloudMart Product Service",version="1.0.0")
Instrumentator().instrument(app).expose(app)
@app.on_event("startup")
def startup(): Base.metadata.create_all(engine)
@app.get("/health/live")
def live(): return {"status":"alive","service":"product-service"}
@app.get("/health/ready")
def ready():
    try:
        with engine.connect() as c:c.exec_driver_sql("SELECT 1")
        redis.ping()
        return {"status":"ready"}
    except Exception: raise HTTPException(503,"database or redis unavailable")
@app.get("/products")
def list_products():
    try:
        cached=redis.get("products:all")
        if cached:return json.loads(cached)
    except Exception: pass
    with Session() as db:
        rows=db.scalars(select(Product).order_by(Product.id.desc())).all()
        result=[{"id":p.id,"name":p.name,"description":p.description,"price":float(p.price),"stock":p.stock} for p in rows]
    try:redis.setex("products:all",30,json.dumps(result))
    except Exception:pass
    return result
@app.get("/products/{product_id}")
def get_product(product_id:int):
    with Session() as db:
        p=db.get(Product,product_id)
        if not p:raise HTTPException(404,"Product not found")
        return {"id":p.id,"name":p.name,"description":p.description,"price":float(p.price),"stock":p.stock}
@app.post("/products",status_code=201)
def create_product(data:ProductIn):
    with Session() as db:
        p=Product(**data.model_dump());db.add(p);db.commit();db.refresh(p)
        try:redis.delete("products:all")
        except Exception:pass
        return {"id":p.id,"name":p.name,"description":p.description,"price":float(p.price),"stock":p.stock}
@app.patch("/products/{product_id}/stock")
def adjust_stock(product_id:int, quantity:int):
    with Session() as db:
        p=db.get(Product,product_id)
        if not p:raise HTTPException(404,"Product not found")
        if p.stock+quantity<0:raise HTTPException(409,"Insufficient stock")
        p.stock+=quantity;db.commit()
        try:redis.delete("products:all")
        except Exception:pass
        return {"id":p.id,"stock":p.stock}
