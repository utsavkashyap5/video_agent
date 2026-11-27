import static_ffmpeg
static_ffmpeg.add_paths() 
import yt_dlp 
from pydub import AudioSegment 
import os
from typing import Any, cast


DOWNLOAD_DIR = "downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

def download_youtube_audio(url:str) -> str:
    output_path = os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
    }
    with yt_dlp.YoutubeDL(cast(Any, ydl_opts)) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info).replace(".webm", ".wav").replace(".m4a", ".wav")
    return filename

data=download_youtube_audio("https://www.youtube.com/watch?v=5MgBikgcWnY")

def convert_to_wav(input_path:str) -> str:
    #Convert any audio/video file to wav format
    output_path = os.path.splitext(input_path)[0]+"_converted.wav"
    audio = AudioSegment.from_file(input_path)
    audio = audio.set_channels(1).set_frame_rate(16000) #khz
    audio.export(output_path,format="wav")
    return output_path

final_data = convert_to_wav(data)

def chunk_audio(wav_path:str ,chunk_minutes:int = 10) ->list:
    audio = AudioSegment.from_wav(wav_path)
    chunk_ms = chunk_minutes * 60 *1000

    chunks = []

    for i , start in enumerate(range(0,len(audio),chunk_ms)):
        chunk = audio[start:start+chunk_ms]
        chunk_path = f"{wav_path}_chunk_{i}.wav"
        chunk.export(chunk_path,format ="wav")

        chunks.append(chunk_path)

    return chunks

chunk_audio(final_data)