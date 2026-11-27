import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    conninfo=os.getenv("DATABASE_URL", ""),
    min_size=1,
    max_size=12,
    kwargs={"row_factory": dict_row},
    open=False,
)
