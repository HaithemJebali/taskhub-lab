# A minimal package index for the lab (stands in for pypi.org and for Nordlicht's internal index)
FROM python:3.12-slim
RUN pip install pypiserver==2.3.2
EXPOSE 8080
CMD ["pypi-server", "run", "-p", "8080", "-a", ".", "-P", ".", "--overwrite", "/packages"]
