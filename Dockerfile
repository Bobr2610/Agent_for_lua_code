FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y lua5.3 liblua5.3-dev luarocks bash && \
    LUA_INCDIR=/usr/include/lua5.3 luarocks --lua-version=5.3 install luacheck && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080
CMD ["python", "-m", "rag_engine.kb.ingest", "&&", "uvicorn", "rag_engine.api.app:app", "--host", "0.0.0.0", "--port", "8080"]