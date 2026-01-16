# Pake PHP 8.2 Alpine biar ringan
FROM php:8.2-cli-alpine

WORKDIR /app

# Install git dan unzip (dibutuhin Composer)
RUN apk add --no-cache git unzip

# Install Composer dari image resminya (Trik Praktis)
COPY --from=composer:latest /usr/bin/composer /usr/bin/composer

# Copy file composer
COPY composer.json .

# Install library Predis
RUN composer install

# Copy kodingan PHP
COPY . .

# Expose port
EXPOSE 80

# Jalanin PHP Built-in Server
CMD ["php", "-S", "0.0.0.0:80", "index.php"]