from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import sessionmaker
from core.config import settings

# Usually POSTGRES_SERVER is the service name (e.g., 'vps-postgres') 
# when running docker-compose, but we fetch from settings
# postgresql+psycopg2:// EXPLICITO, no "postgresql://" a secas. El 2026-11-27 un
# redespliegue reconstruyo la imagen, resolvio una SQLAlchemy mas nueva en la que
# el conector por omision de "postgresql://" dejo de ser psycopg2, y el backend
# entro en bucle con ModuleNotFoundError: No module named 'psycopg'. El sitio
# estuvo caido. Nombrar el conector quita la dependencia de cual sea el de turno.
SQLALCHEMY_DATABASE_URL = f"postgresql+psycopg2://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@{settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"

# Este Postgres es COMPARTIDO con los demas proyectos del VPS y tiene
# max_connections=100. Lo que este pool reserve se lo quita a los otros, asi que
# el tamano se elige pensando en el vecindario y no solo en este servicio.
#
# Medido el 2026-11-26: con pool_size=5 habia 5 conexiones ociosas abiertas desde
# hacia mas de 11 horas sin una sola visita, y max_overflow=10 permitia llegar a
# 15 en un pico. Para un portfolio con un unico proceso de uvicorn es de sobra.
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    pool_pre_ping=True,   # comprueba la conexion antes de usarla: evita las muertas
    # pool_recycle NO mantiene las conexiones "calientes" —el comentario anterior
    # decia eso y es al reves—: DESCARTA la conexion que lleve mas de este tiempo
    # abierta la proxima vez que se saque del pool. Sirve contra conexiones que el
    # servidor o un cortafuegos cerraron por su cuenta sin avisar.
    pool_recycle=300,
    # 1 en reposo. FastAPI atiende los endpoints sincronos en un pool de hilos, asi
    # que dos visitas simultaneas piden dos conexiones: de ahi el margen. Las de
    # overflow SQLAlchemy las cierra al devolverlas, no las guarda, asi que pasado
    # el pico se vuelve a 1. Techo 5 en vez de 15.
    pool_size=1,
    max_overflow=4,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
