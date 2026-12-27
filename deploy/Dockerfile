FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY soc/*.py soc/
COPY examples/cold.json examples/
COPY examples/warm.json examples/
COPY examples/deep.json examples/
COPY examples/s2idle.json examples/
COPY examples/slow-resume.json examples/
COPY deploy/check.py deploy/
USER 10001:10001
CMD ["python","-m","deploy.check"]
