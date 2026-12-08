# Build from the repository root: the console imports the agent package.
FROM python:3.12-slim
WORKDIR /app
COPY agent/requirements.txt agent/requirements.txt
RUN pip install --no-cache-dir -r agent/requirements.txt
COPY agent/__init__.py agent/agent.py agent/search.py agent/tools.py agent/
COPY FrontEnd/server.py FrontEnd/live.py FrontEnd/maps.py FrontEnd/sanitizer.py FrontEnd/
COPY FrontEnd/static FrontEnd/static
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1
CMD ["python", "FrontEnd/server.py"]
