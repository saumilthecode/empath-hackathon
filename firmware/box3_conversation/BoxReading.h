#pragma once

#include <stddef.h>
#include <stdint.h>

struct TextLine {
  size_t end;
  size_t next;
};

// Return a complete display line and the start of the following line.
// A long unbroken word can span lines without losing any characters.
inline TextLine nextTextLine(const char* text, size_t length, size_t start, size_t columns) {
  size_t end = start;
  size_t lastSpace = start;
  while (end < length && end - start < columns && text[end] != '\n') {
    if (text[end] == ' ') lastSpace = end;
    ++end;
  }
  if (end < length && text[end] != '\n' && text[end] != ' ' && lastSpace > start) {
    return {lastSpace, lastSpace + 1};
  }
  return {end, end < length && (text[end] == '\n' || text[end] == ' ') ? end + 1 : end};
}

inline int clampReadingScroll(int offset, int contentHeight, int viewportHeight) {
  const int limit = contentHeight > viewportHeight ? contentHeight - viewportHeight : 0;
  if (offset < 0) return 0;
  return offset > limit ? limit : offset;
}

inline size_t countTextLines(const char* text, size_t length, size_t columns) {
  size_t lines = 0;
  for (size_t start = 0; start < length; ++lines) {
    start = nextTextLine(text, length, start, columns).next;
  }
  return lines;
}
