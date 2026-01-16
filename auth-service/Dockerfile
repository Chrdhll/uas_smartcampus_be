FROM node:18-alpine

WORKDIR /usr/src/app

# Copy package json dulu biar cache layer docker optimal
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy semua source code
COPY . .

# Expose port service
EXPOSE 3000

# Command jalanin aplikasi
CMD ["npm", "start"]