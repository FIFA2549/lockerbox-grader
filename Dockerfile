FROM eclipse-temurin:17-jdk-jammy

# ติดตั้ง Python 3
RUN apt-get update && apt-get install -y python3 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .

EXPOSE 7860
CMD ["python3", "grader.py"]
