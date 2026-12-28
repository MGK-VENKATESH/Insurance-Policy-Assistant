FROM node:22-slim AS charts
WORKDIR /build
COPY package*.json ./
RUN npm ci --omit=dev --ignore-scripts
FROM python:3.11-slim
WORKDIR /project
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=charts /build/node_modules/echarts/dist/echarts.min.js node_modules/echarts/dist/echarts.min.js
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8130"]
