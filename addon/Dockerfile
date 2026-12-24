FROM python:3.13-alpine
RUN apk add --no-cache openssh-server openssh-keygen tzdata \
 && pip install --no-cache-dir icalendar==7.3.3 recurring-ical-events==3.10.3 pillow==13.0.0 \
 && adduser -D -s /bin/sh display && echo 'display:*' | chpasswd -e
ENV TZ=Europe/Madrid PYTHONUNBUFFERED=1
COPY sshd_config /etc/ssh/kindle_sshd_config
COPY *.py glyphs.json /app/
CMD ["python3", "/app/run.py"]
