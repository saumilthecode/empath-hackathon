#pragma once

#include <vector>

#include "BoxDisplay.h"
#include "BoxReading.h"

enum class View { Home, Incoming, Draft, Source, Explanation, Confirm, ConfirmPlayback,
                  QuickWords, AllWords, QuickSpoken, Feedback, MicOptions, Recording, Clip,
                  ListeningWork, ListenReview, Pulse };
enum class Action { None, Home, Incoming, Draft, Clarify, HearIncoming, HearDraft, Mic,
                    RecordThem, RecordMe, StopCapture, UseClip, CancelClip,
                    ConfirmShare, Share, Discard, PlayDraft, StopSound, QuickWords,
                    TooLoud, MoreTime, Break, Water, Help, Okay, Source, Explain,
                    DismissCheckIn, OpenFeedback, FeedbackHelped, FeedbackMore,
                    ListenReview, AskAloud, AllWords, NextWords, PriorWords, FixedWords, SayAgain,
                    Space, GoHome, CantTalk, QuietPlace, Headphones, OpenPulse };

struct Button {
  int16_t x;
  int16_t y;
  int16_t w;
  int16_t h;
  Action action;
};

constexpr uint16_t cream = 0xF77C;
constexpr uint16_t forest = 0x19A5;
constexpr uint16_t muted = 0x4A88;
constexpr uint16_t olive = 0xCED5;
constexpr uint16_t faded = 0xDF1A;
constexpr uint16_t warning = 0xA286;
constexpr uint16_t white = 0xFFFF;
constexpr uint16_t rgb565(uint8_t r, uint8_t g, uint8_t b) {
  return uint16_t((r & 0xF8) << 8) | uint16_t((g & 0xFC) << 3) | (b >> 3);
}
constexpr uint16_t quickBackground = rgb565(27, 53, 41);
constexpr uint16_t quickButton = rgb565(47, 80, 62);
constexpr uint16_t quickLight = rgb565(223, 239, 219);
constexpr uint16_t quickHalo = rgb565(154, 205, 145);
constexpr uint16_t listenButton = rgb565(37, 65, 77);

Button buttons[12];
uint8_t buttonCount = 0;
constexpr uint8_t reviewColumns = 24;

struct ScreenTextLine {
  int16_t y;
  String text;
};

struct ScreenControl {
  const char* label;
  bool enabled;
};

std::vector<ScreenTextLine> screenLines;
std::vector<ScreenControl> screenControls;

void rememberScreenText(const String& text, int16_t y) {
  if (text.length()) screenLines.push_back({y, text});
}

// Built-in GFX type is ASCII. Common smart punctuation has a readable equivalent.
// Unsupported glyphs are marked and block sharing from the on-device preview.
String screenText(const String& text, bool* lossy = nullptr) {
  String result;
  result.reserve(text.length());
  for (size_t i = 0; i < text.length(); ++i) {
    const uint8_t byte = text[i];
    if (byte < 0x80) {
      if (byte >= ' ' || byte == '\n') result += char(byte);
      else if (byte == '\t' || byte == '\r') result += ' ';
      continue;
    }
    const uint8_t length = byte < 0xE0 ? 2 : (byte < 0xF0 ? 3 : 4);
    if (byte == 0xE2 && i + 2 < text.length() && uint8_t(text[i+1]) == 0x80) {
      const uint8_t ending = text[i+2];
      const char* replacement = nullptr;
      switch (ending) {
        case 0x98: case 0x99: replacement = "'"; break;
        case 0x9C: case 0x9D: replacement = "\""; break;
        case 0x93: case 0x94: replacement = "-"; break;
        case 0xA6: replacement = "..."; break;
      }
      if (replacement) {
        result += replacement;
        i += 2;
        continue;
      }
    }
    result += '?';
    if (lossy) *lossy = true;
    i += length - 1;
  }
  return result;
}

void textAt(const String& value, int16_t x, int16_t y, uint8_t size = 1, uint16_t color = forest,
            bool condensed = false, bool remember = true) {
  if (remember) rememberScreenText(value, y);
  if (condensed) canvas->setTextSize(1, size);
  else canvas->setTextSize(size);
  canvas->setTextColor(color);
  canvas->setTextWrap(false);
  canvas->setCursor(x, y);
  canvas->print(value);
}

void addButton(int16_t x, int16_t y, int16_t w, int16_t h, Action action) {
  if (action != Action::None && buttonCount < sizeof(buttons) / sizeof(buttons[0])) {
    buttons[buttonCount++] = {x, y, w, h, action};
  }
}

void drawButtonLabel(const char* title, int16_t x, int16_t y, int16_t w, int16_t h, uint16_t color) {
  const int length = strlen(title);
  const int columns = (w - 8) / 12;
  const auto line = nextTextLine(title, length, 0, columns);
  if (length <= columns) {
    textAt(title, x + (w - length * 12) / 2, y + (h - 16) / 2, 2, color, false, false);
  } else if (h >= 40 && line.next > line.end && int(length - line.next) <= columns) {
    const String first = String(title).substring(0, line.end);
    const String second = title + line.next;
    textAt(first, x + (w - int(first.length()) * 12) / 2, y + (h - 34) / 2, 2, color, false, false);
    textAt(second, x + (w - int(second.length()) * 12) / 2, y + (h - 34) / 2 + 18, 2, color, false, false);
  } else {
    textAt(title, x + (w - length * 6) / 2, y + (h - 16) / 2, 2, color, true, false);
  }
}

void drawButton(const char* title, int16_t x, int16_t y, int16_t w, int16_t h,
                Action action, bool primary = false) {
  screenControls.push_back({title, action != Action::None});
  const uint16_t fill = action == Action::None ? faded : (primary ? forest : olive);
  const uint16_t color = action == Action::None ? muted : (primary ? white : forest);
  canvas->fillRoundRect(x, y, w, h, 7, fill);
  drawButtonLabel(title, x, y, w, h, color);
  addButton(x, y, w, h, action);
}

void drawWordButton(const char* title, int16_t x, int16_t y, int16_t w, int16_t h, Action action,
                    bool suggested = false) {
  screenControls.push_back({title, action != Action::None});
  canvas->fillRoundRect(x, y, w, h, 7, quickButton);
  if (suggested) canvas->drawRoundRect(x, y, w, h, 7, quickHalo);
  drawButtonLabel(title, x, y, w, h, quickLight);
  addButton(x, y, w, h, action);
}

Action actionAt(uint16_t x, uint16_t y) {
  for (uint8_t i = 0; i < buttonCount; ++i) {
    const auto& b = buttons[i];
    if (x >= b.x && x < b.x+b.w && y >= b.y && y < b.y+b.h) return b.action;
  }
  return Action::None;
}

size_t drawWrapped(const String& text, size_t offset, size_t rows, bool render,
                   int y = 80, uint8_t columns = reviewColumns, int x = 12, int lineHeight = 20) {
  const size_t start = offset;
  for (size_t row = 0; row < rows && offset < text.length(); ++row) {
    const auto line = nextTextLine(text.c_str(), text.length(), offset, columns);
    if (render) textAt(text.substring(offset, line.end), x, y + row * lineHeight, 2, forest, false, false);
    offset = line.next;
  }
  if (render) rememberScreenText(text.substring(start, offset), y);
  return offset;
}
