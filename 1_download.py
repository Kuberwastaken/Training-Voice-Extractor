import yt_dlp
import os

def download_video(url, output_filename="input_video"):
    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': f'{output_filename}.%(ext)s',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    
    # Find the downloaded file (it might differ based on extension)
    files = [f for f in os.listdir('.') if f.startswith(output_filename)]
    return files[0] if files else None

if __name__ == "__main__":
    url = input("Enter YouTube URL: ").strip()
    filename = download_video(url)
    print(f"Downloaded: {filename}")
