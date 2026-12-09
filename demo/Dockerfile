FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
RUN adduser -D -u 65534 -H nobody 2>/dev/null || true
USER 65534:65534
EXPOSE 8080
ENV PORT=8080 BASE=/demo STATE=/data/state.json QUEUE=/data/queue PYTHONDONTWRITEBYTECODE=1
HEALTHCHECK --interval=30s --timeout=3s CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/demo/healthz',timeout=2).status==200 else 1)"
CMD ["python3","/app/app.py"]
