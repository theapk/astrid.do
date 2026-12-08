# astrid.do — single-file static document, served by nginx.
FROM nginx:1.29-alpine

# The site is one self-contained HTML file; no build step, no framework.
COPY site/ /usr/share/nginx/html/
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
