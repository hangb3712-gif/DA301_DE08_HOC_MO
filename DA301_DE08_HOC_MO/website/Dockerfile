FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir -r DA301_DE08_HOC_MO/requirements.txt
ENV PORT=8000
EXPOSE 8000
CMD ["python", "DA301_DE08_HOC_MO/website/server.py"]
