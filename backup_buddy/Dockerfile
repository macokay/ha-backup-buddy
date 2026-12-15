FROM tailscale/tailscale:v1.106.4@sha256:f35eb2bb8142b452a8f3bd04b163406200c3a28cb11437b539efdec9bad23a9c
RUN apk add --no-cache python3 rclone socat apache2-utils
COPY *.py /app/
ENTRYPOINT ["python3", "-u", "/app/app.py"]
CMD []
