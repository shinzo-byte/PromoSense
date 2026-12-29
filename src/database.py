"""Environment-based MySQL connections used by loaders and services."""

import os

from sqlalchemy import URL, create_engine


def mysql_engine(database="promosense", *, local_infile=False, read_only=False):
    socket = os.getenv("MYSQL_UNIX_SOCKET")
    options = {"local_infile": local_infile, "connect_timeout": 10}
    if socket:
        options["unix_socket"] = socket
    username = os.getenv("MYSQL_RO_USER", "promosense_reader") if read_only else os.getenv("MYSQL_USER", "promosense_app")
    password = os.getenv("MYSQL_RO_PASSWORD") if read_only else os.getenv("MYSQL_PASSWORD")
    if read_only and username.casefold() in {"root", "admin", "promosense_app"}:
        raise ValueError("Use a dedicated MySQL account with view-only grants")
    url = URL.create(
        "mysql+pymysql",
        username=username,
        password=password,
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=database,
        query={"charset": "utf8mb4"},
    )
    return create_engine(url, connect_args=options, pool_pre_ping=True, hide_parameters=True)
