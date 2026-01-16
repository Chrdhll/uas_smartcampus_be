# Stage 1: Build
FROM golang:1.21-alpine AS builder

WORKDIR /app

# 1. COPY SEMUANYA DULU 
COPY . .

# 2. SEKARANG BARU RUN TIDY
# Karena main.go udah ada, dia bakal baca import-nya dan download library yang benar
RUN go mod tidy

# 3. Build aplikasi
RUN go build -o main .

# Stage 2: Run (Image kosong)
FROM alpine:latest
WORKDIR /root/
COPY --from=builder /app/main .

# Expose port
EXPOSE 8080

# Jalanin
CMD ["./main"]