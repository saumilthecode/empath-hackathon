#pragma once

#include "BoxDisplay.h"

enum class View { Home, Incoming, Draft, Source, Explanation, Confirm, ConfirmPlayback,
                  QuickWords, MicOptions, Recording, Clip };
enum class Action { None, Home, Incoming, Draft, Clarify, HearIncoming, HearDraft, Mic,
                    RecordThem, RecordMe, StopCapture, UseClip, CancelClip, Previous,
                    Next, ConfirmShare, Share, Discard, PlayDraft, StopSound, QuickWords,
                    TooLoud, MoreTime, Break, Water, Help, Okay, Source, Explain };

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

Button buttons[8];
uint8_t buttonCount = 0;
constexpr uint8_t reviewColumns = 25;
constexpr uint8_t linesPerPage = 4;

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

void textAt(const String& value, int16_t x, int16_t y, uint8_t size = 1, uint16_t color = forest) {
  canvas->setTextSize(size);
  canvas->setTextColor(color);
  canvas->setTextWrap(false);
  canvas->setCursor(x, y);
  canvas->print(value);
}

void drawButton(const char* title, int16_t x, int16_t y, int16_t w, int16_t h,
                Action action, bool primary = false) {
  const uint16_t fill = action == Action::None ? faded : (primary ? forest : olive);
  canvas->fillRoundRect(x, y, w, h, 7, fill);
  const uint8_t size = strlen(title) * 12 < w - 8 ? 2 : 1;
  const int16_t textWidth = strlen(title) * 6 * size;
  const uint16_t color = action == Action::None ? muted : (primary ? white : forest);
  textAt(title, x + (w - textWidth) / 2, y + (h - 8 * size) / 2, size, color);
  if (action != Action::None && buttonCount < sizeof(buttons)/sizeof(buttons[0])) {
    buttons[buttonCount++] = {x, y, w, h, action};
  }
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
  for (size_t row = 0; row < rows && offset < text.length(); ++row) {
    const size_t start = offset;
    size_t boundary = text.indexOf('\n', start);
    if (boundary == size_t(-1)) boundary = text.length();
    const size_t width = boundary - start;
    if (width > columns) {
      offset = start + columns;
      const int space = text.lastIndexOf(' ', offset);
      if (space > int(start)) offset = space;
    } else {
      offset = boundary;
    }
    if (render) textAt(text.substring(start, offset), x, y + row * lineHeight, 2);
    if (offset < text.length() && (text[offset] == '\n' || text[offset] == ' ')) ++offset;
  }
  return offset;
}

size_t pageStart(const String& text, uint16_t page) {
  size_t offset = 0;
  while (page-- && offset < text.length()) offset = drawWrapped(text, offset, linesPerPage, false);
  return offset;
}
