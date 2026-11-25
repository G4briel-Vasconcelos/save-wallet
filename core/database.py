import flet as ft
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base


CONN = "sqlite:///app_save_wallet/data/save_wallet.db"

engine = create_engine(CONN)
Session = sessionmaker(bind=engine)
session = Session()
Base = declarative_base()