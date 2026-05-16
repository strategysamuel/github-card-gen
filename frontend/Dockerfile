FROM nginx:alpine

# Copy the frontend file
COPY index.html /usr/share/nginx/html/index.html.template

# Use a custom entrypoint script to substitute the backend URL
RUN echo '#!/bin/sh' > /docker-entrypoint.d/40-subst-backend-url.sh && \
    echo 'envsubst "\$BACKEND_URL" < /usr/share/nginx/html/index.html.template > /usr/share/nginx/html/index.html' >> /docker-entrypoint.d/40-subst-backend-url.sh && \
    chmod +x /docker-entrypoint.d/40-subst-backend-url.sh

# Default environment variable
ENV BACKEND_URL=http://localhost:8080

EXPOSE 80
