import asyncio
import ctypes
import os
from PIL import Image, ImageFilter

# WinRT & Windows API
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
from winrt.windows.storage.streams import DataReader
import winrt.windows.foundation as foundation

# --- CẤU HÌNH ---
DEFAULT_WALLPAPER_PATH = r"C:\Users\giang\OneDrive\Desktop\mediaWallpaper\background.jpg"
TEMP_COVER_PATH = "temp_cover.jpg"
FINAL_WALLPAPER_PATH = os.path.abspath("final_wallpaper.jpg")

def get_screen_resolution():
    user32 = ctypes.windll.user32
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

def generate_background_image(original_image_path, save_path):
    try:
        screen_w, screen_h = get_screen_resolution()
        img = Image.open(original_image_path)
        if img.mode == 'RGBA': img = img.convert('RGB')

        bg_img = img.copy()
        img_ratio = img.width / img.height
        screen_ratio = screen_w / screen_h
        
        if screen_ratio > img_ratio:
            new_w = screen_w
            new_h = int(new_w / img_ratio)
        else:
            new_h = screen_h
            new_w = int(new_h * img_ratio)
            
        bg_img = bg_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = (new_w - screen_w) / 2
        top = (new_h - screen_h) / 2
        bg_img = bg_img.crop((left, top, left + screen_w, top + screen_h))
        bg_img = bg_img.filter(ImageFilter.GaussianBlur(radius=30))
        
        target_h = int(screen_h * 0.70)
        target_w = int(target_h * (img.width / img.height))
        img_resized = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        
        pos_x = (screen_w - target_w) // 2
        pos_y = (screen_h - target_h) // 2
        bg_img.paste(img_resized, (pos_x, pos_y))
        
        bg_img = bg_img.convert('RGB') 
        bg_img.save(save_path, quality=95)
        return True
    except Exception as e:
        print(f"Lỗi xử lý ảnh: {e}")
        return False

def set_wallpaper(image_path):
    try:
        if os.path.exists(image_path):
            ctypes.windll.user32.SystemParametersInfoW(20, 0, image_path, 3)
    except Exception as e:
        print(f"Lỗi set wallpaper: {e}")

async def get_media_info():
    """
    Lấy thông tin media VÀ trạng thái Playback
    Returns: (info, app_id, status_code)
    """
    try:
        sessions = await GlobalSystemMediaTransportControlsSessionManager.request_async()
        current_session = sessions.get_current_session()
        
        if current_session:
            info = await current_session.try_get_media_properties_async()
            source_app_id = current_session.source_app_user_model_id
            
            # --- LẤY TRẠNG THÁI PHÁT ---
            # 4 = Playing, 5 = Paused, 3 = Stopped
            playback_info = current_session.get_playback_info()
            status = playback_info.playback_status 
            
            return info, source_app_id, status
            
    except Exception:
        return None, None, None
    return None, None, None

async def read_stream_to_file(thumbnail_ref, filename):
    try:
        read_stream = await thumbnail_ref.open_read_async()
        size = read_stream.size
        reader = DataReader(read_stream)
        await reader.load_async(size)
        data = bytearray(size)
        reader.read_bytes(data)
        with open(filename, 'wb') as f:
            f.write(data)
        return True
    except Exception:
        return False

async def main():
    print("--- SPOTIFY WALLPAPER: AUTO PAUSE/RESUME ---")
    print(f"Ảnh mặc định: {DEFAULT_WALLPAPER_PATH}")
    
    last_title = ""
    is_default_set = False 
    
    while True:
        media_props, app_name, status = await get_media_info()
        
        # Điều kiện để hiện bìa Album:
        # 1. Có thông tin bài hát (media_props)
        # 2. Là app Spotify (app_name chứa 'spotify')
        # 3. Đang phát nhạc (status == 4)
        
        is_playing_spotify = False
        
        if media_props and app_name and status == 4:
            if "spotify" in app_name.lower():
                is_playing_spotify = True

        # --- LOGIC CHUYỂN ĐỔI ---
        
        if is_playing_spotify:
            # Đang nghe nhạc -> Set hình bìa album
            title = media_props.title
            is_default_set = False
            
            if title != last_title:
                print(f"\n🎵 Playing: {title}")
                thumbnail_ref = media_props.thumbnail
                if thumbnail_ref:
                    if await read_stream_to_file(thumbnail_ref, TEMP_COVER_PATH):
                        if generate_background_image(TEMP_COVER_PATH, FINAL_WALLPAPER_PATH):
                            set_wallpaper(FINAL_WALLPAPER_PATH)
                            print("--> Đã cập nhật Cover Art!")
                last_title = title
        
        else:
            # Không nghe nhạc (Pause, Stop, hoặc App khác) -> Về mặc định
            if not is_default_set:
                print("\n⏸ Đã Pause/Tắt Spotify. Về hình mặc định...")
                set_wallpaper(DEFAULT_WALLPAPER_PATH)
                is_default_set = True
                last_title = "" # Reset title

        await asyncio.sleep(2) # Check mỗi 2 giây cho lẹ

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBye bye!")