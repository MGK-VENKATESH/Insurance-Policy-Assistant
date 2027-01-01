FROM nginx:1.28.0-alpine@sha256:30f1c0d78e0ad60901648be663a710bdadf19e4c10ac6782c235200619158284
COPY nginx.conf /etc/nginx/nginx.conf
USER 101:101
HEALTHCHECK --interval=20s --timeout=3s CMD wget -qO- http://127.0.0.1:8193/health || exit 1
ENTRYPOINT ["nginx","-g","daemon off;"]
