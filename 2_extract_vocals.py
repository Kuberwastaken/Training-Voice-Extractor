import subprocess
import os
import sys

def extract_vocals(input_file):
    """
    Extracts vocals using Demucs (Facebook's source separation model).
    Note: Standard ffmpeg filters cannot robustly separate vocals from noise/effects.
    Demucs uses AI but relies on ffmpeg for processing.
    """
    
    # Check if demucs is installed
    try:
        subprocess.run(["demucs", "--help"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        print("Error: 'demucs' not found. Please run: pip install demucs")
        sys.exit(1)

    print(f"Processing {input_file}...")
    
    # Run Demucs
    # --two-stems=vocals: separates into 'vocals' and 'no_vocals' (faster)
    # -n htdemucs: uses high quality hybrid transformer model
    cmd = [
        "demucs",
        "--two-stems=vocals",
        "-o", "separated_audio",
        input_file
    ]
    
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error running demucs: {e}")
        return None

    # Locate the output file
    # Demucs creates: separated_audio/htdemucs/{track_name}/vocals.wav
    filename = os.path.splitext(os.path.basename(input_file))[0]
    
    # Handle potential filename sanitization by demucs (spaces -> _) if needed
    # But usually it respects the name if simple.
    expected_dir = os.path.join("separated_audio", "htdemucs", filename)
    vocals_path = os.path.join(expected_dir, "vocals.wav")
    
    if os.path.exists(vocals_path):
        return vocals_path
        
    # Fallback search if name didn't match exactly
    for root, dirs, files in os.walk("separated_audio"):
        if "vocals.wav" in files and filename in root:
             return os.path.join(root, "vocals.wav")
             
    return None

if __name__ == "__main__":
    target_file = None
    
    if len(sys.argv) > 1:
        target_file = sys.argv[1]
    else:
        # Find input file from step 1
        input_files = [f for f in os.listdir('.') if f.startswith("input_video") and f.endswith(('.mp3', '.mp4', '.wav', '.m4a'))]
        if input_files:
            target_file = input_files[0]
            
    if not target_file:
        # Fallback: look for ANY audio/video file if only one exists?
        # Let's just list all valid extensions and pick the most likely one (largest?) or first.
        # This helps if user downloaded manually with random name.
        files = [f for f in os.listdir('.') if f.endswith(('.mp3', '.mp4', '.wav', '.m4a')) and not f.startswith("separated")]
        if len(files) == 1:
             target_file = files[0]
             print(f"Auto-detected input file: {target_file}")
        elif len(files) > 1:
             print(f"Multiple files found: {files}. Please specify one as an argument.")
             sys.exit(1)

    if not target_file:
        print("No input file found. Please provide a filename as an argument.")
        sys.exit(1)
        
    input_path = target_file
    print(f"Found input: {input_path}")
    
    vocals_file = extract_vocals(input_path)
    if vocals_file:
        print(f"Success! Vocals extracted to: {vocals_file}")
    else:
        print("Failed to find distinct vocals file.")
