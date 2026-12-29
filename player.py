import array
import math
import os

import pygame

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()
pygame.mixer.init()

WIDTH, HEIGHT = 800, 380
PLAYER_WIDTH = 520
BACKGROUND = (30, 32, 38)
PANEL = (43, 46, 54)
TEXT = (240, 240, 240)
MUTED = (165, 170, 180)
ACCENT = (90, 160, 250)
BUTTON = (65, 70, 82)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Reprodutor de música")
font = pygame.font.Font(None, 26)
small_font = pygame.font.Font(None, 21)
clock = pygame.time.Clock()

FFT_SIZE = 1024
BAR_COUNT = 28
duration = 0.0
position_offset = 0.0
is_paused = False
track_loaded = False
track_path = ""
audio_samples = array.array("h")
sample_rate = 0
sample_channels = 0
visual_levels = [0.0] * BAR_COUNT
status = "Abra um arquivo MP3 para começar."
seeking = False
seek_position = 0.0
browser_open = False
browser_path = os.path.expanduser("~")
browser_entries = []
browser_error = ""
browser_scroll = 0
playlist_folder = ""
playlist_tracks = []
playlist_scroll = 0

progress_rect = pygame.Rect(30, 105, PLAYER_WIDTH - 60, 12)
visualizer_rect = pygame.Rect(35, 165, PLAYER_WIDTH - 70, 90)
playlist_rect = pygame.Rect(535, 20, WIDTH - 550, HEIGHT - 40)
browser_rect = pygame.Rect(35, 25, WIDTH - 70, HEIGHT - 50)


def format_time(seconds):
    seconds = max(0, int(seconds))
    minutes, remainder = divmod(seconds, 60)
    return f"{minutes:02d}:{remainder:02d}"


def refresh_browser():
    global browser_entries, browser_error, browser_scroll
    try:
        folders = []
        files = []
        skipped_entries = 0
        with os.scandir(browser_path) as entries:
            for entry in entries:
                try:
                    if entry.is_dir():
                        folders.append((entry.name, True))
                    elif entry.is_file() and entry.name.lower().endswith(".mp3"):
                        files.append((entry.name, False))
                except OSError:
                    skipped_entries += 1
        browser_entries = [("..", True)]
        browser_entries.extend(sorted(folders, key=lambda item: item[0].lower()))
        browser_entries.extend(sorted(files, key=lambda item: item[0].lower()))
        browser_error = (
            f"{skipped_entries} item(ns) ignorado(s): sem permissão de acesso."
            if skipped_entries
            else ""
        )
    except PermissionError as error:
        browser_entries = [("..", True)]
        browser_error = f"Acesso negado à pasta. Verifique as permissões: {error}"
    except OSError as error:
        browser_entries = [("..", True)]
        browser_error = f"Não foi possível abrir a pasta: {error}"
    browser_scroll = 0


def open_browser():
    global browser_open, browser_path
    browser_path = playlist_folder or os.path.expanduser("~")
    refresh_browser()
    browser_open = True


def load_folder_playlist(folder):
    global playlist_folder, playlist_tracks, playlist_scroll, status
    try:
        tracks = []
        skipped_entries = 0
        with os.scandir(folder) as entries:
            for entry in entries:
                try:
                    if entry.is_file() and entry.name.lower().endswith(".mp3"):
                        tracks.append(entry.path)
                except OSError:
                    skipped_entries += 1
        playlist_tracks = sorted(
            tracks,
            key=lambda path: os.path.basename(path).lower(),
        )
    except PermissionError as error:
        playlist_tracks = []
        status = f"Acesso negado à pasta. Verifique as permissões: {error}"
        return
    except OSError as error:
        playlist_tracks = []
        status = f"Não foi possível carregar a pasta: {error}"
        return
    playlist_folder = folder
    playlist_scroll = 0
    status = f"{len(playlist_tracks)} música(s) na playlist."
    if skipped_entries:
        status += f" {skipped_entries} item(ns) ignorado(s) por falta de acesso."


def load_track(path):
    global duration, position_offset, is_paused, track_loaded
    global track_path, status, audio_samples, sample_rate, sample_channels
    global visual_levels
    try:
        pygame.mixer.music.load(path)
    except pygame.error as error:
        status = f"Não foi possível abrir o arquivo: {error}"
        return

    track_path = path
    track_loaded = True
    position_offset = 0
    is_paused = False
    visual_levels = [0.0] * BAR_COUNT
    try:
        sound = pygame.mixer.Sound(path)
        duration = sound.get_length()
        mixer_info = pygame.mixer.get_init()
        if mixer_info is None or mixer_info[1] != -16:
            raise pygame.error("O mixer não está configurado para áudio PCM de 16 bits.")
        sample_rate, _, sample_channels = mixer_info
        audio_samples = array.array("h")
        audio_samples.frombytes(sound.get_raw())
        status = ""
    except pygame.error:
        duration = 0
        audio_samples = array.array("h")
        status = "Arquivo carregado; duração indisponível para a barra."
    pygame.mixer.music.play()


def play():
    global is_paused, position_offset
    if track_loaded:
        pygame.mixer.music.play()
        is_paused = False
        position_offset = 0


def pause():
    global is_paused
    if track_loaded:
        pygame.mixer.music.pause()
        is_paused = True


def resume():
    global is_paused
    if track_loaded:
        pygame.mixer.music.unpause()
        is_paused = False


def stop():
    global is_paused, position_offset
    pygame.mixer.music.stop()
    is_paused = False
    position_offset = 0


def current_position():
    if not track_loaded or duration <= 0:
        return 0.0
    if not pygame.mixer.music.get_busy() and not is_paused:
        return duration if pygame.mixer.music.get_pos() >= 0 else 0.0
    elapsed = pygame.mixer.music.get_pos() / 1000
    if elapsed < 0:
        return 0.0
    return min(duration, max(0.0, elapsed + position_offset))


def seek_to(position):
    global is_paused, position_offset
    if not track_loaded or duration <= 0:
        return
    position = min(duration, max(0.0, position))
    try:
        if is_paused:
            pygame.mixer.music.set_pos(position)
            pygame.mixer.music.unpause()
        elif pygame.mixer.music.get_busy():
            pygame.mixer.music.set_pos(position)
        else:
            pygame.mixer.music.play(start=position)
        is_paused = False
        elapsed = pygame.mixer.music.get_pos() / 1000
        position_offset = position - max(0.0, elapsed)
    except pygame.error as error:
        global status
        status = f"Não foi possível buscar essa posição: {error}"


def draw_text(text, x, y, color=TEXT, current_font=font):
    image = current_font.render(text, True, color)
    screen.blit(image, (x, y))


def draw_button(label, rect, mouse_position):
    color = ACCENT if rect.collidepoint(mouse_position) else BUTTON
    pygame.draw.rect(screen, color, rect, border_radius=6)
    image = small_font.render(label, True, TEXT)
    screen.blit(image, image.get_rect(center=rect.center))


def analyze_spectrum(position):
    if not audio_samples or sample_rate <= 0 or sample_channels <= 0:
        return [0.0] * BAR_COUNT

    start_frame = int(position * sample_rate)
    total_frames = len(audio_samples) // sample_channels
    if start_frame >= total_frames:
        return [0.0] * BAR_COUNT

    values = [0j] * FFT_SIZE
    for i in range(FFT_SIZE):
        frame = start_frame + i
        if frame >= total_frames:
            break
        sample_index = frame * sample_channels
        sample = 0
        for channel in range(sample_channels):
            sample += audio_samples[sample_index + channel]
        sample /= sample_channels * 32768
        window = 0.5 - 0.5 * math.cos(2 * math.pi * i / (FFT_SIZE - 1))
        values[i] = complex(sample * window, 0)

    j = 0
    for i in range(1, FFT_SIZE):
        bit = FFT_SIZE >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            values[i], values[j] = values[j], values[i]

    size = 2
    while size <= FFT_SIZE:
        angle = -2 * math.pi / size
        step = complex(math.cos(angle), math.sin(angle))
        half = size // 2
        for start in range(0, FFT_SIZE, size):
            factor = 1 + 0j
            for offset in range(half):
                even = values[start + offset]
                odd = factor * values[start + offset + half]
                values[start + offset] = even + odd
                values[start + offset + half] = even - odd
                factor *= step
        size *= 2

    max_frequency = min(16000, sample_rate / 2)
    levels = []
    for bar in range(BAR_COUNT):
        low_frequency = 40 * (max_frequency / 40) ** (bar / BAR_COUNT)
        high_frequency = 40 * (max_frequency / 40) ** ((bar + 1) / BAR_COUNT)
        first_bin = max(1, int(low_frequency * FFT_SIZE / sample_rate))
        last_bin = max(first_bin + 1, int(high_frequency * FFT_SIZE / sample_rate))
        last_bin = min(last_bin, FFT_SIZE // 2 + 1)
        magnitude = max(
            (abs(values[index]) * 2 / FFT_SIZE for index in range(first_bin, last_bin)),
            default=0.0,
        )
        decibels = 20 * math.log10(max(magnitude, 0.00001))
        levels.append(min(1.0, max(0.0, (decibels + 55) / 45)))
    return levels


def draw_visualizer(position):
    targets = analyze_spectrum(position)
    for index, target in enumerate(targets):
        visual_levels[index] = max(target, visual_levels[index] * 0.88)

    pygame.draw.rect(screen, BACKGROUND, visualizer_rect, border_radius=6)
    draw_text("Equalizador", visualizer_rect.x, visualizer_rect.y - 23, MUTED, small_font)
    gap = 3
    bar_width = (visualizer_rect.width - gap * (BAR_COUNT - 1)) // BAR_COUNT
    bottom = visualizer_rect.bottom - 8
    max_height = visualizer_rect.height - 16
    for index, level in enumerate(visual_levels):
        height = max(2, int(level * max_height))
        x = visualizer_rect.x + index * (bar_width + gap)
        rect = pygame.Rect(x, bottom - height, bar_width, height)
        pygame.draw.rect(screen, ACCENT, rect, border_radius=2)


def draw_player(mouse_position):
    screen.fill(BACKGROUND)
    pygame.draw.rect(
        screen,
        PANEL,
        (15, 15, PLAYER_WIDTH - 30, HEIGHT - 30),
        border_radius=10,
    )

    title = os.path.basename(track_path) if track_path else "Nenhuma música selecionada"
    draw_text(title[:45], 30, 35)

    position = seek_position if seeking else current_position()
    pygame.draw.rect(screen, BUTTON, progress_rect, border_radius=6)
    fraction = position / duration if duration > 0 else 0
    fill_width = int(progress_rect.width * min(1.0, max(0.0, fraction)))
    if fill_width:
        pygame.draw.rect(
            screen,
            ACCENT,
            (progress_rect.x, progress_rect.y, fill_width, progress_rect.height),
            border_radius=6,
        )
    knob_x = progress_rect.x + fill_width
    pygame.draw.circle(screen, TEXT, (knob_x, progress_rect.centery), 8)

    total = format_time(duration) if duration > 0 else "--:--"
    draw_text(
        f"{format_time(position)} / {total}",
        30,
        125,
        MUTED,
        small_font,
    )
    draw_visualizer(position)
    if status:
        draw_text(status[:67], 30, 270, MUTED, small_font)

    buttons = [
        ("Abrir MP3", pygame.Rect(30, 295, 90, 34)),
        ("Play", pygame.Rect(128, 295, 65, 34)),
        ("Pause", pygame.Rect(201, 295, 70, 34)),
        ("Continuar", pygame.Rect(279, 295, 90, 34)),
        ("Stop", pygame.Rect(377, 295, 65, 34)),
    ]
    for label, rect in buttons:
        draw_button(label, rect, mouse_position)
    return buttons


def draw_playlist(mouse_position):
    pygame.draw.rect(screen, PANEL, playlist_rect, border_radius=10)
    draw_text("Playlist da pasta", playlist_rect.x + 12, playlist_rect.y + 12)

    folder_name = os.path.basename(os.path.normpath(playlist_folder))
    if not folder_name:
        folder_name = "Nenhuma pasta selecionada"
    draw_text(
        folder_name[:24],
        playlist_rect.x + 12,
        playlist_rect.y + 42,
        MUTED,
        small_font,
    )

    list_top = playlist_rect.y + 72
    list_bottom = playlist_rect.bottom - 12
    visible_rows = max(1, (list_bottom - list_top) // 27)
    visible_tracks = playlist_tracks[playlist_scroll : playlist_scroll + visible_rows]
    for row, path in enumerate(visible_tracks):
        y = list_top + row * 27
        row_rect = pygame.Rect(playlist_rect.x + 8, y, playlist_rect.width - 16, 25)
        if path == track_path:
            pygame.draw.rect(screen, ACCENT, row_rect, border_radius=4)
        elif row_rect.collidepoint(mouse_position):
            pygame.draw.rect(screen, BUTTON, row_rect, border_radius=4)
        draw_text(
            os.path.basename(path)[:27],
            row_rect.x + 7,
            y + 4,
            TEXT,
            small_font,
        )

    if not playlist_tracks:
        draw_text(
            "Abra uma pasta com MP3.",
            playlist_rect.x + 12,
            list_top + 4,
            MUTED,
            small_font,
        )
    return list_top, list_bottom, visible_rows


def draw_browser(mouse_position):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))
    screen.blit(overlay, (0, 0))
    pygame.draw.rect(screen, PANEL, browser_rect, border_radius=8)
    draw_text("Escolha um MP3", browser_rect.x + 14, browser_rect.y + 10)
    folder_button = pygame.Rect(browser_rect.right - 155, browser_rect.y + 7, 140, 27)
    draw_button("Usar esta pasta", folder_button, mouse_position)
    path_text = browser_path
    while small_font.size(path_text)[0] > browser_rect.width - 30:
        path_text = "..." + path_text[4:]
    draw_text(path_text, browser_rect.x + 14, browser_rect.y + 38, MUTED, small_font)

    list_top = browser_rect.y + 68
    list_bottom = browser_rect.bottom - 12
    visible_rows = max(1, (list_bottom - list_top) // 25)
    for row, (name, is_directory) in enumerate(
        browser_entries[browser_scroll : browser_scroll + visible_rows]
    ):
        y = list_top + row * 25
        row_rect = pygame.Rect(browser_rect.x + 8, y, browser_rect.width - 16, 24)
        if row_rect.collidepoint(mouse_position):
            pygame.draw.rect(screen, BUTTON, row_rect, border_radius=4)
        prefix = "[Pasta] " if is_directory else ""
        draw_text(prefix + name[:48], row_rect.x + 7, y + 3, TEXT, small_font)

    if browser_error:
        draw_text(browser_error[:65], browser_rect.x + 14, browser_rect.bottom - 30, MUTED, small_font)
    return list_top, list_bottom, visible_rows, folder_button


def handle_browser_click(position, list_top, list_bottom, visible_rows, folder_button):
    global browser_open, browser_path
    global browser_scroll
    _, y = position
    if folder_button.collidepoint(position):
        load_folder_playlist(browser_path)
        browser_open = False
        return
    if not browser_rect.collidepoint(position):
        browser_open = False
        return
    if not list_top <= y < list_bottom:
        return
    row = (y - list_top) // 25
    index = browser_scroll + row
    if index >= len(browser_entries) or row >= visible_rows:
        return
    name, is_directory = browser_entries[index]
    selected_path = os.path.join(browser_path, name)
    if is_directory:
        browser_path = os.path.dirname(browser_path) if name == ".." else selected_path
        refresh_browser()
    else:
        load_folder_playlist(browser_path)
        load_track(selected_path)
        browser_open = False


running = True
while running:
    mouse_position = pygame.mouse.get_pos()
    buttons = draw_player(mouse_position)
    playlist_rows = draw_playlist(mouse_position)
    browser_rows = None
    if browser_open:
        browser_rows = draw_browser(mouse_position)
    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif browser_open:
            if event.type == pygame.MOUSEWHEEL:
                max_scroll = max(0, len(browser_entries) - browser_rows[2])
                browser_scroll = min(max_scroll, max(0, browser_scroll - event.y))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                handle_browser_click(event.pos, *browser_rows)
        elif event.type == pygame.MOUSEWHEEL and playlist_rect.collidepoint(mouse_position):
            max_scroll = max(0, len(playlist_tracks) - playlist_rows[2])
            playlist_scroll = min(max_scroll, max(0, playlist_scroll - event.y))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if playlist_rect.collidepoint(event.pos):
                list_top, list_bottom, visible_rows = playlist_rows
                if list_top <= event.pos[1] < list_bottom:
                    row = (event.pos[1] - list_top) // 27
                    track_index = playlist_scroll + row
                    if track_index < len(playlist_tracks) and row < visible_rows:
                        load_track(playlist_tracks[track_index])
            elif progress_rect.inflate(0, 16).collidepoint(event.pos) and duration > 0:
                seeking = True
                relative_x = min(
                    progress_rect.width,
                    max(0, event.pos[0] - progress_rect.x),
                )
                seek_position = duration * relative_x / progress_rect.width
            else:
                for label, rect in buttons:
                    if rect.collidepoint(event.pos):
                        if label == "Abrir MP3":
                            open_browser()
                        elif label == "Play":
                            play()
                        elif label == "Pause":
                            pause()
                        elif label == "Continuar":
                            resume()
                        elif label == "Stop":
                            stop()
                        break
        elif event.type == pygame.MOUSEMOTION and seeking:
            relative_x = min(
                progress_rect.width,
                max(0, event.pos[0] - progress_rect.x),
            )
            seek_position = duration * relative_x / progress_rect.width
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and seeking:
            seeking = False
            seek_to(seek_position)

    clock.tick(60)

pygame.quit()
