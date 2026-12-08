# astrid.do — single-file static document, served by nginx.
FROM nginx:1.29-alpine

# The site is one self-contained HTML file; no build step, no framework.
COPY site/ /usr/share/nginx/html/

# Explicit defaults: no directory listing, no caching surprises on redeploy.
RUN printf 'server {\n\
  listen 80;\n\
  server_name _;\n\
  root /usr/share/nginx/html;\n\
  index index.html;\n\
  charset utf-8;\n\
  location = /index.html {\n\
    add_header Cache-Control "no-cache";\n\
  }\n\
  location / {\n\
    try_files $uri $uri/ =404;\n\
  }\n\
}\n' > /etc/nginx/conf.d/default.conf

EXPOSE 80
