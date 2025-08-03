import requests

# URL yang diambil langsung dari data yang Anda berikan
url = "https://v19.tiktokcdn.com/5b16611a546aee526c205d03bc1b7edf/688f6d44/video/tos/alisg/tos-alisg-pve-0037c001/o4PYo71wNCugTALjODnRGejAQtI8Asee5ZNGIc/?a=1233&bti=NEBzNTY6QGo6OjZALnAjNDQuYCMxNDNg&ch=0&cr=0&dr=0&er=0&lr=all&net=0&cd=0%7C0%7C0%7C0&cv=1&br=1972&bt=986&cs=0&ds=6&ft=XsFb_qT0m7jPD12RPeyT3wULSDyKMeF~O5&mime_type=video_mp4&qs=0&rc=PDg5ZGY4aGU5aTg0ODg5M0BpanV2M205cjw8eTMzODczNEBfXjEwLzVjXmExMzBjLWIyYSNnZ2FqMmRramFgLS1kMTFzcw%3D%3D&vvpl=1&l=20250802220729B9DB52E0E731AA4F0B22&btag=e00088000&cc=4","moneyLeftToGet":"$0.0305","musicAuthor":"HISTOGEOGRAPHY","musicId":"7483465132429970177","musicTitle":"original"

# Header minimal yang dikirim oleh browser biasa.
# Perhatikan, ini TIDAK SAMA dengan header yang dikirim aplikasi aslinya.
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
}

print(f"🚀 Mencoba mengakses URL:\n{url}\n")

try:
    # Lakukan request GET sederhana
    response = requests.get(url, headers=headers, timeout=10)

    # Cetak hasil dari server
    print("--- HASIL DARI SERVER ---")
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        print("✅ SUKSES (Sangat tidak mungkin terjadi)")
        print("Content-Type:", response.headers.get('Content-Type'))
    else:
        print("❌ GAGAL SEPERTI YANG DIPREDIKSI")
        print("Server menolak permintaan.")
        # Mencetak sebagian kecil dari body respons untuk melihat pesan error
        print("Pesan Error dari Server (sebagian):\n", response.text[:200])

except requests.exceptions.RequestException as e:
    print(f"🚨 Terjadi error koneksi: {e}")
