FROM tailscale/tailscale:v1.104.7@sha256:72c1e19e0aedca96b8533bbb0b4368564410ff20b17e53b804eb6c1f04a31be4
RUN apk add --no-cache python3 rclone socat apache2-utils
COPY *.py /app/
ENTRYPOINT ["python3", "-u", "/app/app.py"]
CMD []
