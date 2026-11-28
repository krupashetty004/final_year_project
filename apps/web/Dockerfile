FROM node:22-bookworm-slim AS builder
WORKDIR /app
RUN npm install --global bun@1.3.5
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile
COPY index.html tsconfig.json vite.config.ts ./
COPY src ./src
COPY public ./public
ENV VITE_LIVE_API_BASE_URL=/live-api/v1 VITE_LIVE_ONLY=true
RUN npm run build
FROM nginx:1.27-alpine
COPY apps/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 8080
CMD ["nginx","-g","daemon off;"]
