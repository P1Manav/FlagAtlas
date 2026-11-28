FROM node:22-alpine AS build

WORKDIR /app
COPY package*.json ./
RUN npm install --legacy-peer-deps

COPY . .
RUN npm run build

FROM nginx:alpine
ENV PORT=5173
ENV BACKEND_URL=http://flagatlas-backend:8100

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 5173
EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --retries=10 --start-period=5s \
  CMD wget -q -O - http://127.0.0.1:${PORT}/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
