<?php

require 'vendor/autoload.php';

// --- HEADER CORS & JSON (PENTING BUAT FLUTTER) ---
header("Content-Type: application/json");
header("Access-Control-Allow-Origin: *");
header("Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS");
header("Access-Control-Allow-Headers: Content-Type, Authorization");

// Handle Preflight Request (Biar Flutter/Web gak error merah)
if ($_SERVER['REQUEST_METHOD'] == 'OPTIONS') {
    http_response_code(200);
    exit();
}

// --- KONEKSI REDIS ---
try {
    $client = new Predis\Client([
        'scheme' => 'tcp',
        'host'   => 'redis_db', // Pastikan sesuai docker-compose
        'port'   => 6379,
    ]);
} catch (Exception $e) {
    http_response_code(500);
    echo json_encode(["error" => "Gagal konek ke Redis: " . $e->getMessage()]);
    exit();
}

$method = $_SERVER['REQUEST_METHOD'];
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);

// ROUTING: KITA KUNCI DI /news SAJA (Biar Flutter Lo Gak Error)
if ($path === '/news' || $path === '/news/') {

    // =============================================================
    // GET: AMBIL SEMUA BERITA
    // =============================================================
    if ($method === 'GET') {
        $newsList = $client->lrange('campus_news', 0, -1);
        $formattedNews = [];

        foreach ($newsList as $item) {
            $formattedNews[] = json_decode($item, true);
        }

        // Output Array Murni (Sesuai maunya Flutter)
        echo json_encode($formattedNews);
    }

    // =============================================================
    // POST: TAMBAH BERITA BARU
    // =============================================================
    elseif ($method === 'POST') {
        $input = json_decode(file_get_contents('php://input'), true);

        if (!$input || !isset($input['title']) || !isset($input['content'])) {
            http_response_code(400);
            echo json_encode(["message" => "Title dan Content wajib diisi"]);
            exit();
        }

        date_default_timezone_set('Asia/Jakarta');
        $newItem = json_encode([
            "id" => uniqid(),
            "title" => $input['title'],
            "content" => $input['content'],
            "date" => date("d-m-Y H:i") . " WIB"
        ]);

        $client->lpush('campus_news', [$newItem]);
        echo json_encode(["status" => "success", "message" => "Berita diposting!"]);
    }

    // =============================================================
    // PUT: EDIT BERITA (FULL LOGIC REDIS)
    // =============================================================
    elseif ($method === 'PUT') {
        $input = json_decode(file_get_contents('php://input'), true);

        // Validasi ID Wajib Ada
        if (!$input || !isset($input['id'])) {
            http_response_code(400);
            echo json_encode(["message" => "ID wajib dikirim di Body JSON"]);
            exit();
        }

        // 1. Ambil semua data dari Redis
        $allNews = $client->lrange('campus_news', 0, -1);
        $found = false;
        $newList = [];

        // 2. Loop & Cari ID yang cocok
        foreach ($allNews as $itemJson) {
            $item = json_decode($itemJson, true);

            // Bandingkan ID (String Comparison)
            if (isset($item['id']) && (string)$item['id'] === (string)$input['id']) {
                $found = true;
                // Update datanya
                $item['title'] = isset($input['title']) ? $input['title'] : $item['title'];
                $item['content'] = isset($input['content']) ? $input['content'] : $item['content'];
                // Update tanggal biar kelihatan ada perubahan
                $item['date'] = date("d-m-Y H:i") . " WIB";
            }

            // Masukkan (baik yang diedit maupun yang tidak) ke list sementara
            $newList[] = json_encode($item);
        }

        if ($found) {
            // 3. Hapus Key Lama (Reset List)
            $client->del(['campus_news']);

            // 4. Masukkan ulang semua data (REVERSE biar urutan gak kebalik)
            // LPUSH itu nambah ke depan, jadi kalau kita loop biasa, urutannya kebalik.
            // Makanya harus di-reverse dulu.
            foreach (array_reverse($newList) as $n) {
                $client->lpush('campus_news', [$n]);
            }
            echo json_encode(["status" => "success", "message" => "Berita berhasil diupdate!"]);
        } else {
            http_response_code(404);
            echo json_encode(["message" => "ID Berita tidak ditemukan"]);
        }
    }

    // =============================================================
    // DELETE: HAPUS BERITA (FULL LOGIC REDIS)
    // =============================================================
    elseif ($method === 'DELETE') {
        $input = json_decode(file_get_contents('php://input'), true);

        if (!$input || !isset($input['id'])) {
            http_response_code(400);
            echo json_encode(["message" => "ID wajib dikirim di Body JSON"]);
            exit();
        }

        $allNews = $client->lrange('campus_news', 0, -1);
        $newList = [];
        $deleted = false;

        foreach ($allNews as $itemJson) {
            $item = json_decode($itemJson, true);

            // Kalau ketemu ID yang mau dihapus, SKIP (jangan dimasukin ke list baru)
            if (isset($item['id']) && (string)$item['id'] === (string)$input['id']) {
                $deleted = true;
                continue;
            }
            $newList[] = $itemJson;
        }

        if ($deleted) {
            // Reset & Tulis Ulang
            $client->del(['campus_news']);

            // Cek dulu, kalau list kosong jangan diloop error nanti
            if (count($newList) > 0) {
                foreach (array_reverse($newList) as $n) {
                    $client->lpush('campus_news', [$n]);
                }
            }
            echo json_encode(["status" => "success", "message" => "Berita berhasil dihapus!"]);
        } else {
            http_response_code(404);
            echo json_encode(["message" => "Berita tidak ditemukan"]);
        }
    }

} else {
    // Kalau URL salah
    echo json_encode(["message" => "Endpoint salah. Gunakan /news"]);
}
