FROM tailscale/tailscale:v1.106.6@sha256:b6f00ab1c0a8423591e587847c58ac21f64c043fc644a161a7f85791dbd94f45
RUN apk add --no-cache python3 rclone socat apache2-utils
COPY *.py /app/
ENTRYPOINT ["python3", "-u", "/app/app.py"]
CMD []
