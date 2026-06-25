import os
import io
import json
import subprocess
from fastapi.testclient import TestClient
from main import app
from app.managers.project_manager import ProjectManager
from app.config.settings import settings

client = TestClient(app)

def create_valid_mp4(path: str):
    # Generate a 12-second black video with a silent audio track using ffmpeg
    subprocess.run([
        settings.FFMPEG_BINARY, "-y",
        "-f", "lavfi", "-i", "color=c=black:s=640x360:d=12",
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=12",
        "-c:v", "libx264", "-c:a", "aac",
        path
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

def run_verification():
    print("Starting verification for Milestone 2B...")

    # 1. Generate valid dummy video
    test_vid_path = "test_input.mp4"
    try:
        create_valid_mp4(test_vid_path)
    except Exception as e:
        print(f"Failed to generate test video: {e}")
        return

    # 4. Create a project using POST /projects.
    response = client.post("/projects", data={"name": "Test Project 2B"})
    if response.status_code != 201:
        print(f"Failed to create project: {response.text}")
        return
        
    project_data = response.json()
    project_id = project_data["id"]
    print(f"Project created with ID: {project_id}")

    # 5. Upload a sample MP4.
    with open(test_vid_path, "rb") as f:
        files = {"file": ("sample.mp4", f, "video/mp4")}
        upload_response = client.post(f"/projects/{project_id}/upload", files=files)
    
    if upload_response.status_code != 200:
        print(f"Failed to upload video and run pipeline: {upload_response.text}")
        return
        
    updated_project = upload_response.json()
    print("Video uploaded and preprocessing pipeline ran successfully.")

    # 6. Confirm project.json is generated correctly.
    project_json_path = settings.PROJECTS_DIR / project_id / "project.json"
    if not project_json_path.exists():
        print("project.json not found!")
        return
        
    with open(project_json_path, "r", encoding="utf-8") as f:
        saved_data = json.load(f)
        
    video_meta = saved_data.get("video", {})
    if video_meta.get("filename") != "sample.mp4":
        print(f"project.json does not have the correct filename. Got: {video_meta.get('filename')}")
        return
        
    if video_meta.get("duration", 0) <= 0:
        print("Metadata extraction failed: Duration is 0 or missing.")
        return
        
    print(f"Metadata verified: {video_meta['width']}x{video_meta['height']}, {video_meta['duration']}s")
    
    thumbnails = video_meta.get("thumbnails", [])
    if not thumbnails:
        print("No thumbnails found in project.json")
        return
        
    print(f"Thumbnails recorded in project.json: {len(thumbnails)}")
    
    # 7. Confirm the uploaded file and extracted outputs are stored correctly.
    project_dir = settings.PROJECTS_DIR / project_id
    expected_file = project_dir / "media" / "original.mp4"
    if not expected_file.exists():
        print(f"Original video not found at {expected_file}")
        return
        
    audio_file = project_dir / "media" / "audio.wav"
    if not audio_file.exists():
        print(f"Audio extraction failed, {audio_file} not found.")
        return

    thumb_file = project_dir / "thumbnails" / thumbnails[0]["file"]
    if not thumb_file.exists():
        print(f"Thumbnail not generated on disk at {thumb_file}")
        return

    print("Pipeline artifacts stored correctly.")
    
    # Cleanup project
    ProjectManager.delete_project(project_id)
    if os.path.exists(test_vid_path):
        os.remove(test_vid_path)
    print("All verifications passed successfully!")

if __name__ == "__main__":
    run_verification()
