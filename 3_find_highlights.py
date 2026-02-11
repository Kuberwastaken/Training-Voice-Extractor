import webrtcvad
import contextlib
import wave
import collections
import subprocess
import os
import sys

# Using pydub to handle audio conversion for VAD if needed
try:
    from pydub import AudioSegment
except ImportError:
    print("pydub not installed. Run: pip install pydub")
    sys.exit(1)

def read_wave(path):
    """
    Reads a .wav file.
    Converts to 16kHz mono PCM if needed for VAD processing.
    """
    try:
        audio = AudioSegment.from_file(path)
    except Exception as e:
        print(f"Error reading audio: {e}")
        return None, None, None
        
    duration_s = len(audio) / 1000.0
    
    # Webrtcvad requires 16000Hz, 32000Hz or 48000Hz + Mono + 16-bit PCM
    # Demucs output might be float32 stereo 44.1k
    audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
    
    return audio, getattr(audio, "raw_data", None), 16000

class Frame(object):
    """Represents a "frame" of audio data."""
    def __init__(self, bytes, timestamp, duration):
        self.bytes = bytes
        self.timestamp = timestamp
        self.duration = duration

def frame_generator(frame_duration_ms, audio, sample_rate):
    """Generates audio frames from PCM audio data."""
    n = int(sample_rate * (frame_duration_ms / 1000.0) * 2) # 2 bytes per sample
    offset = 0
    timestamp = 0.0
    duration = (float(n) / sample_rate) / 2.0
    while offset + n < len(audio):
        yield Frame(audio[offset:offset + n], timestamp, duration)
        timestamp += duration
        offset += n

def find_best_minute(wav_path, duration=60):
    """
    Finds the 60-second window with the most speech activity.
    """
    print(f"Analyzing speech density in {wav_path}...")
    
    audio_obj, pcm_data, sample_rate = read_wave(wav_path)
    if not pcm_data:
        return None

    vad = webrtcvad.Vad(3) # Aggressiveness mode 3 (most aggressive filtering of non-speech)

    frame_duration_ms = 30
    frames = list(frame_generator(frame_duration_ms, pcm_data, sample_rate))
    
    # Mark each frame as speech or not
    is_speech = []
    for frame in frames:
        try:
            is_speech.append(vad.is_speech(frame.bytes, sample_rate))
        except:
            is_speech.append(False)

    # Convert to boolean array (1 for speech, 0 for silence)
    speech_mask = [1 if x else 0 for x in is_speech]
    
    # Sliding window
    frames_per_window = int((duration * 1000) / frame_duration_ms)
    
    if len(speech_mask) < frames_per_window:
        print("Audio is shorter than requested duration. Returning full clip.")
        return 0, len(speech_mask) * frame_duration_ms / 1000.0

    max_speech_count = -1
    best_start_idx = 0
    
    # Simple sliding window sum
    # Optimize: O(n) using running sum
    current_speech = sum(speech_mask[:frames_per_window])
    max_speech_count = current_speech
    
    for i in range(1, len(speech_mask) - frames_per_window):
        # Subtract leaving frame, add entering frame
        current_speech = current_speech - speech_mask[i-1] + speech_mask[i + frames_per_window - 1]
        
        if current_speech > max_speech_count:
            max_speech_count = current_speech
            best_start_idx = i

    best_start_time = best_start_idx * (frame_duration_ms / 1000.0)
    print(f"Found best segment starting at {best_start_time:.2f}s with {max_speech_count} speech frames.")
    
    return best_start_time, duration

def extract_segment(input_file, start_time, duration, output_file=None):
    """
    Extracts the segment using ffmpeg (via subprocess).
    """
    if not output_file:
        base, ext = os.path.splitext(input_file)
        output_file = f"{base}_highlight{ext}" # preserve extension
        
    cmd = [
        "ffmpeg",
        "-y", # Overwrite
        "-ss", str(start_time),
        "-t", str(duration),
        "-i", input_file,
    ]
    
    # If same container, -c copy is fast.
    # If different (e.g. mp4 -> wav), we cannot use copy.
    # Here we default to same extension, so copy is usually safe.
    # However, for accurate cuts on video, -c copy might snap to keyframes.
    # For audio (wav), it's sample accurate. 
    # Let's use -c copy for unrelated streams (video) but if user asks for extraction from video to wav...
    
    # We'll just stick to "copy" if extensions match, or re-encode if not.
    
    in_ext = os.path.splitext(input_file)[1].lower()
    out_ext = os.path.splitext(output_file)[1].lower()
    
    if in_ext == out_ext:
        cmd.extend(["-c", "copy"])
    # else let ffmpeg decide codec
    
    cmd.append(output_file)
    
    print(f"Extraction command: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)
    return output_file

if __name__ == "__main__":
    # Find the vocals file first (from step 2) OR fallback to input_video (if step 2 skipped)
    # Ideally we find the vocals.wav in separated_audio
    
    target_file = None
    
    # Check args
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        # Search for vocals in known location
        for root, dirs, files in os.walk("separated_audio"):
            if "vocals.wav" in files:
                target_file = os.path.join(root, "vocals.wav")
                break
                
    if not target_file:
         # Fallback to input_video if no vocals found? (User request implies chain: download -> separate -> cut)
         # But the logic "cut part of person speaking" works best on vocals.
         input_files = [f for f in os.listdir('.') if f.startswith("input_video")]
         if input_files:
             target_file = input_files[0]
             print(f"Warning: No separated vocals found. Analyzing original file: {target_file}")
    
    if not target_file:
        print("No audio file found to analyze. Run step 1 & 2 first.")
        sys.exit(1)
        
    start, dur = find_best_minute(target_file)
    
    if start is not None:
        extract_segment(target_file, start, dur)
        print(f"Exported highlight to highlight.wav")
