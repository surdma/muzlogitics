FROM python:3.12-slim

RUN mkdir app

WORKDIR /app

EXPOSE 8000

COPY . /app

RUN pip install -r requirements.txt

# RUN pip install poetry

# RUN poetry install

ENV SECRET_KEY=${SECRET_KEY}
ENV PORT=${PORT}

RUN python manage.py makemigrations
RUN python manage.py migrate
RUN python manage.py collectstatic --noinput
