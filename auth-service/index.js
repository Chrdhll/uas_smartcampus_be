const express = require("express");
const mysql = require("mysql2/promise"); // Pakai versi Promise
const bodyParser = require("body-parser");
const bcrypt = require("bcryptjs");
const jwt = require("jsonwebtoken");
const cors = require("cors");

const app = express();
const PORT = 3000;
const SECRET_KEY = "kampus_rahasia_super_secure"; // Nanti simpan di env

app.use(cors());
app.use(bodyParser.json());

// Konfigurasi Database
const dbConfig = {
  host: process.env.DB_HOST || "localhost",
  user: process.env.DB_USER || "root",
  password: process.env.DB_PASSWORD || "rootpassword",
  database: process.env.DB_NAME || "auth_db",
};

let db;

// Auto Reconnect Database
// Ini mencegah service crash kalau MySQL belum ready pas container dinyalakan
async function connectDatabase() {
  let retries = 20;
  while (retries) {
    try {
      const connection = await mysql.createConnection({
        host: process.env.DB_HOST || "mysql_db",
        user: process.env.DB_USER || "root",
        password: process.env.DB_PASSWORD || "rootpassword",
      });

      await connection.query(
        `CREATE DATABASE IF NOT EXISTS \`${dbConfig.database}\`;`
      );
      await connection.query(`USE \`${dbConfig.database}\`;`);

      await connection.query(`
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(255) NOT NULL UNIQUE,
                    password VARCHAR(255) NOT NULL,
                    role ENUM('mahasiswa', 'dosen', 'admin') DEFAULT 'mahasiswa',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            `);

      // 1. Cek apakah admin sudah ada?
      const [admins] = await connection.query(
        "SELECT * FROM users WHERE role = 'admin'"
      );

      // 2. Kalau belum ada (length 0), buat admin baru
      if (admins.length === 0) {
        console.log("⚠️ Belum ada admin. Membuat admin default...");

        // Hash password 'admin123'
        const adminPass = await bcrypt.hash("admin123", 10);

        // Insert ke database
        await connection.query(
          "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
          ["admin", adminPass, "admin"]
        );

        console.log(
          "✅ Admin Default berhasil dibuat! (User: admin, Pass: admin123)"
        );
      } else {
        console.log("ℹ️ Admin sudah ada, skip seeding.");
      }

      console.log("✅ Connected to MySQL & Database ready!");
      db = connection;
      break;
    } catch (err) {
      console.error(
        "⚠️ Database connection failed. Retrying in 5 seconds...",
        err.code
      );
      retries -= 1;
      console.log(`Retries left: ${retries}`);
      await new Promise((res) => setTimeout(res, 5000)); // Tunggu 5 detik
    }
  }

  if (!retries) {
    console.error("❌ Could not connect to database after multiple attempts.");
  }
}

// === ROUTES ===

// 1. Register User
app.post("/register", async (req, res) => {
  const { username, password } = req.body;

  if (!username || !password) {
    return res
      .status(400)
      .json({ message: "Username dan password wajib diisi!" });
  }

  try {
    // Cek user duplikat
    const [existing] = await db.query(
      "SELECT * FROM users WHERE username = ?",
      [username]
    );
    if (existing.length > 0) {
      return res.status(409).json({ message: "Username sudah terdaftar" });
    }

    // Enkripsi password
    const hashedPassword = await bcrypt.hash(password, 10);

    await db.query(
      "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
      [username, hashedPassword, "mahasiswa"]
    );

    res.status(201).json({ message: "Register berhasil! Silakan login." });
  } catch (err) {
    console.error(err);
    res.status(500).json({ message: "Server error" });
  }
});

// 2. Login User
app.post("/login", async (req, res) => {
  const { username, password } = req.body;

  try {
    // Cari user
    const [users] = await db.query("SELECT * FROM users WHERE username = ?", [
      username,
    ]);
    if (users.length === 0) {
      return res.status(401).json({ message: "Username atau password salah." });
    }

    const user = users[0];

    // Cek Password
    const isMatch = await bcrypt.compare(password, user.password);
    if (!isMatch) {
      return res.status(401).json({ message: "Username atau password salah." });
    }

    // Buat Token (JWT) biar bisa dipakai akses service lain
    const token = jwt.sign(
      { id: user.id, username: user.username, role: user.role },
      SECRET_KEY,
      { expiresIn: "1d" }
    );

    res.json({
      message: "Login sukses",
      token: token,
      user: {
        id: user.id,
        username: user.username,
        role: user.role,
      },
    });
  } catch (err) {
    console.error(err);
    res.status(500).json({ message: "Server error" });
  }
});

// 3. Cek Profil (Butuh Token)
// Ini contoh middleware sederhana buat proteksi route
const verifyToken = (req, res, next) => {
  const bearerHeader = req.headers["authorization"];

  if (typeof bearerHeader !== "undefined") {
    const bearer = bearerHeader.split(" ");
    const bearerToken = bearer[1];
    jwt.verify(bearerToken, SECRET_KEY, (err, authData) => {
      if (err) return res.status(403).json({ message: "Token tidak valid" });
      req.user = authData;
      next();
    });
  } else {
    res.status(403).json({ message: "Butuh token" });
  }
};

app.get("/me", verifyToken, (req, res) => {
  res.json({
    message: "Ini data profilmu",
    data: req.user,
  });
});

// Jalankan Server setelah connect DB
connectDatabase().then(() => {
  app.listen(PORT, () => {
    console.log(`🚀 Auth Service running on port ${PORT}`);
  });
});
