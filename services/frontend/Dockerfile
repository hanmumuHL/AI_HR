FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    streamlit>=1.35 \
    plotly>=5.22 \
    streamlit-echarts>=1.29 \
    pyvis>=0.3 \
    httpx>=0.27

COPY . .

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
