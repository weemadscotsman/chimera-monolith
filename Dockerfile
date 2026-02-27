# MoldySpot Full Stack Dockerfile
FROM node:20-alpine AS frontend-builder

# Build frontend
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Backend stage
FROM node:20-alpine AS backend

WORKDIR /app/backend
COPY backend/package*.json ./
RUN npm ci --production
COPY backend/dist/ ./dist/
COPY backend/data/ ./data/

# Python gateway stage
FROM python:3.11-alpine AS gateway

WORKDIR /app
RUN pip install fastapi uvicorn httpx slowapi limits python-dotenv
COPY main.py ./

# Final stage - combine everything
FROM node:20-alpine

# Install Python and supervisord
RUN apk add --no-cache python3 py3-pip supervisor

WORKDIR /app

# Copy backend
COPY --from=backend /app/backend ./backend

# Copy frontend build
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Copy gateway
COPY --from=gateway /app ./gateway
RUN pip3 install fastapi uvicorn httpx slowapi limits python-dotenv --break-system-packages

# Copy supervisor config
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Create data directory
RUN mkdir -p /app/backend/data

# Environment variables (override these in production)
ENV NODE_ENV=production
ENV PORT=3001
ENV INTERNAL_API_KEY=change-me-in-production
ENV ADMIN_API_KEY=change-me-in-production

EXPOSE 3001 7345 5173

CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
