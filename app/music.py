"""Music player for your own audio files (mp3, wav, flac, ogg, m4a...). Nothing is bundled."""
import json
import os
import random

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from . import db

AUDIO = (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus")


class Music(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.out, self.p = QAudioOutput(), QMediaPlayer()
        self.p.setAudioOutput(self.out)
        try:
            self.tracks = [t for t in json.loads(db.get_setting("music_tracks", "[]")) if os.path.isfile(t)]
        except ValueError:
            self.tracks = []
        self.i, self.loaded, self.shuffle, self.repeat, self._duck = 0, None, False, "off", False
        self.out.setVolume(float(db.get_setting("music_vol", "0.6") or 0.6))
        self.out.setMuted(db.get_setting("music_muted", "0") == "1")
        self.p.mediaStatusChanged.connect(self._status)

    def _save(self):
        db.set_setting("music_tracks", json.dumps(self.tracks))

    def _status(self, st):
        if st == QMediaPlayer.MediaStatus.EndOfMedia:
            if self.repeat == "one":
                self.p.setPosition(0)
                self.p.play()
            else:
                self.next(auto=True)

    def playing(self):
        return self.p.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def add_files(self, files):
        for f in files:
            if f.lower().endswith(AUDIO) and f not in self.tracks:
                self.tracks.append(f)
        self._save()

    def add_folder(self, d):
        for root, _, fs in os.walk(d):
            self.add_files([os.path.join(root, f) for f in sorted(fs)])

    def remove(self, i):
        if 0 <= i < len(self.tracks):
            self.tracks.pop(i)
            self._save()
            self.loaded = None
            if self.i >= len(self.tracks):
                self.i = 0

    def clear(self):
        self.p.stop()
        self.tracks, self.i, self.loaded = [], 0, None
        self._save()

    def _load(self):
        if not self.tracks:
            return False
        self.i %= len(self.tracks)
        if self.loaded != self.i:
            self.p.setSource(QUrl.fromLocalFile(self.tracks[self.i]))
            self.loaded = self.i
        return True

    def play_index(self, i):
        self.i, self.loaded = i, None
        if self._load():
            self.p.play()

    def toggle(self):
        if self.playing():
            self.p.pause()
        elif self._load():
            self.p.play()

    def next(self, auto=False):
        if not self.tracks:
            return
        if auto and self.repeat == "off" and not self.shuffle and self.i == len(self.tracks) - 1:
            self.p.stop()
            return
        self.play_index(random.randrange(len(self.tracks)) if self.shuffle else self.i + 1)

    def prev(self):
        if self.tracks:
            self.play_index(self.i - 1)

    def seek(self, ms):
        self.p.setPosition(int(ms))

    def set_volume(self, v):
        self.out.setVolume(max(0.0, min(1.0, float(v))))
        db.set_setting("music_vol", self.out.volume())

    def mute(self):
        self.out.setMuted(not self.out.isMuted())
        db.set_setting("music_muted", "1" if self.out.isMuted() else "0")

    def cycle_repeat(self):
        self.repeat = {"off": "all", "all": "one", "one": "off"}[self.repeat]

    def duck(self):
        self._duck = self.playing()
        self.p.pause()

    def restore(self):
        if self._duck:
            self.p.play()
        self._duck = False

    def state(self):
        names = [os.path.basename(t) for t in self.tracks]
        return {"playing": self.playing(), "volume": self.out.volume(), "muted": self.out.isMuted(), "i": self.i, "count": len(names),
                "track": names[self.i] if names and self.loaded is not None else None, "tracks": names, "pos": self.p.position(),
                "dur": self.p.duration(), "shuffle": self.shuffle, "repeat": self.repeat}
