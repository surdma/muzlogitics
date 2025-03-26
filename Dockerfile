# Use a minimal Python base image
FROM python:3.12-slim

# Set the working directory
WORKDIR /app

# Copy project files into the container
COPY . /app

# Install dependencies without cache to keep the image lightweight
RUN pip install --no-cache-dir -r requirements.txt

# Expose the port Django runs on
EXPOSE 8000

# Set environment variables from .env file (handled at runtime)
ENV SECRET_KEY="django-insecure-wf10n2p5x#8pn7i7=fomsdpu!-820z(vx+27ku0cy(+qv_t1tv"
ENV PORT=8000
ENV CSRF_TRUSTED_ORIGINS="https://muzlogitics-production.up.railway.app,https://muzlogitics.onrender.com"
ENV DEBUG=False
ENV ALLOWED_HOSTS="muzlogitics-production.up.railway.app,muzlogitics.onrender.com"

# Run Django migrations and collect static files
RUN python manage.py makemigrations
RUN python manage.py migrate
RUN python manage.py collectstatic --noinput

# Set default command to start the Django server
# CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000"]

