#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string_view>

#include "Arduino.h"
#include "../box3_conversation.ino"

struct DrawnText {
  std::string words;
  int x;
  int y;
  int width;
  int height;
};

class TraceCanvas : public GFXcanvas16 {
 public:
  TraceCanvas() : GFXcanvas16(screenWidth, screenHeight) {}

  size_t print(const String& text) override {
    if (text.length()) {
      const int width = static_cast<int>(text.length()) * 6 * textsize_x;
      assert(getCursorX() >= 0 && getCursorX() + width <= screenWidth);
      lines.push_back({text.c_str(), getCursorX(), getCursorY(), width, 8 * textsize_y});
    }
    return Print::print(text);
  }

  std::vector<DrawnText> lines;
};

TraceCanvas traceCanvas;

void tick() {
  traceCanvas.lines.clear();
  loop();
}

void touch(bool pressed, uint16_t x, uint16_t y) {
  host::touch = {true, pressed, x, y};
  tick();
  assert(!host::touch.pending);
}

Button button(Action action) {
  for (uint8_t i = 0; i < buttonCount; ++i) if (buttons[i].action == action) return buttons[i];
  std::cerr << "Missing action " << static_cast<int>(action) << " in view " << static_cast<int>(view) << '\n';
  std::abort();
}

void tap(Action action) {
  tick();
  const auto target = button(action);
  const auto x = target.x + target.w / 2;
  const auto y = target.y + target.h / 2;
  touch(true, x, y);
  touch(false, x, y);
  tick();
}

void swipe(int from, int to) {
  touch(true, 152, from);
  touch(true, 152, (from + to) / 2);
  touch(true, 152, to);
  touch(false, 152, to);
  tick();
}

void deliver(const JsonDocument& packet) {
  std::string text;
  serializeJson(packet, text);
  text += '\n';
  Serial.input.insert(Serial.input.end(), text.begin(), text.end());
  tick();
  tick();
}

JsonDocument latestEvent(std::string_view name) {
  std::string line;
  std::istringstream records(Serial.output);
  JsonDocument result;
  while (std::getline(records, line)) {
    JsonDocument packet;
    assert(!deserializeJson(packet, line));
    if (name == (packet["event"] | "")) result = packet;
  }
  return result;
}

void verifyScreenMirror() {
  static uint32_t viewId = 0;
  Serial.output.clear();
  JsonDocument request;
  request["state"] = "screen_request";
  request["after"] = 0;
  request["view"] = ++viewId;
  const uint32_t revision = screenRevision;
  deliver(request);
  for (int i = 0; i < 1000 && screenPosition < screenPixelCount; ++i) tick();
  assert(screenPosition == screenPixelCount);
  const std::string_view alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  size_t pixel = 0;
  bool description = false;
  std::string line;
  std::istringstream records(Serial.output);
  while (std::getline(records, line)) {
    JsonDocument packet;
    assert(!deserializeJson(packet, line));
    if (std::string_view(packet["event"] | "") != "screen") continue;
    assert(packet["view"].as<uint32_t>() == viewId);
    assert(packet["revision"].as<uint32_t>() == revision);
    if (packet["words"].is<JsonArrayConst>()) {
      assert(!description && pixel == 0);
      assert(packet["content"] == screenContentRevision);
      description = true;
      const auto words = packet["words"].as<JsonArrayConst>();
      const auto controls = packet["controls"].as<JsonArrayConst>();
      assert(words.size() && controls.size());
      if (view == View::ListenReview) {
        assert(std::string_view(words[0] | "") == "Listen");
        bool foundTranscript = false;
        for (const auto word : words) foundTranscript |= std::string_view(word | "") == transcript.c_str();
        assert(foundTranscript);
        assert(std::string_view(controls[2][0] | "") == "Ask aloud" && controls[2][1] == true);
      } else if (view == View::AllWords) {
        assert(std::string_view(words[0] | "") == "All words");
        assert(std::string_view(controls[1][0] | "") == (allWordsNext ? "Can't talk" : "Too loud"));
      }
      continue;
    }
    assert(description);
    assert(packet["offset"].as<size_t>() == pixel);
    const std::string_view runs = packet["runs"] | "";
    assert(!runs.empty() && runs.size() % 4 == 0);
    for (size_t i = 0; i < runs.size(); i += 4) {
      uint32_t decoded = 0;
      for (size_t j = i; j < i + 4; ++j) {
        const size_t digit = alphabet.find(runs[j]);
        assert(digit != std::string_view::npos);
        decoded = (decoded << 6) | digit;
      }
      const size_t count = decoded >> 16;
      const uint16_t color = uint8_t(decoded >> 8) | (uint16_t(uint8_t(decoded)) << 8);
      assert(count && pixel + count <= screenPixelCount);
      for (size_t j = 0; j < count; ++j) assert(traceCanvas.getBuffer()[pixel++] == color);
    }
  }
  assert(description && pixel == screenPixelCount);
  Serial.output.clear();
  request["after"] = revision;
  deliver(request);
  const auto confirmation = latestEvent("screen");
  assert(confirmation["view"] == viewId && confirmation["revision"] == revision && confirmation["current"] == true);
  assert(confirmation["runs"].isNull());
  Serial.output.clear();
  screenRequested = true;
  sending = true;
  sendScreenChunk();
  sending = false;
  receiving = true;
  sendScreenChunk();
  receiving = false;
  assert(Serial.output.empty() && screenRequested);
  screenRequested = false;
}

void verifyScreenMirrorDuringScroll() {
  JsonDocument request;
  request["state"] = "screen_request";
  request["view"] = 100;
  request["after"] = 0;
  deliver(request);
  const uint32_t sentRevision = screenSendingRevision;
  assert(screenPosition > 0 && screenPosition < screenPixelCount);
  for (int i = 1; i < 1000 && screenPosition < screenPixelCount; ++i) {
    readingOffset = clampReadingScroll(i, readingHeight, readingBottom() - readingTop());
    readingDirty = true;
    tick();
    assert(screenSendingRevision == sentRevision);
  }
  assert(screenPosition == screenPixelCount && screenRevision != sentRevision);
  readingOffset = 0;
  readingDirty = true;
  tick();
}

std::string screenTextBetween(int top, int bottom) {
  std::string result;
  for (const DrawnText& line : traceCanvas.lines) {
    if (line.y < top || line.y + line.height > bottom) continue;
    if (!result.empty()) result += ' ';
    result += line.words;
  }
  return result;
}

void snapshot(const std::filesystem::path& directory, const char* name) {
  for (uint8_t i = 0; i < buttonCount; ++i) {
    const Button& rect = buttons[i];
    assert(rect.x >= 0 && rect.y >= 0 && rect.x + rect.w <= screenWidth && rect.y + rect.h <= screenHeight);
    for (uint8_t j = 0; j < i; ++j) {
      const Button& other = buttons[j];
      assert(rect.x >= other.x + other.w || other.x >= rect.x + rect.w ||
             rect.y >= other.y + other.h || other.y >= rect.y + rect.h);
    }
  }
  std::ofstream output(directory / (std::string(name) + ".rgb"), std::ios::binary);
  for (const uint16_t pixel : host::pixels) {
    output.put(char(((pixel >> 11) & 31) * 255 / 31));
    output.put(char(((pixel >> 5) & 63) * 255 / 63));
    output.put(char((pixel & 31) * 255 / 31));
  }
  assert(output.good());
}

uint32_t sendFixtureClip(Action record = Action::RecordThem, int ticks = 30) {
  tap(record);
  assert(view == View::Recording);
  for (int i = 0; i < ticks; ++i) tick();
  tap(Action::StopCapture);
  if (record == Action::RecordMe) {
    assert(view == View::Clip);
    tap(Action::UseClip);
  }
  assert(view == View::ListeningWork);
  for (int i = 0; i < 32 && sending; ++i) tick();
  assert(waitingForCapture);
  tick();
  const auto started = latestEvent("audio_begin");
  const auto sent = latestEvent("audio_end");
  const uint32_t id = sent["capture_id"] | uint32_t(0);
  assert(!started.isNull() && !sent.isNull());
  assert(id != 0 && id == (started["capture_id"] | uint32_t(0)));
  return id;
}

void verifyTranscriptScroll(std::string_view fullTranscript, const std::filesystem::path& directory) {
  std::vector<bool> seen(readingLines.size());
  const int top = readingTop();
  const int bottom = readingBottom();
  const int maxOffset = clampReadingScroll(readingHeight, readingHeight, bottom - top);
  bool inTranscript = false;
  bool capturedTranscript = false;
  std::string readBack;
  for (int count = 0; count < 20; ++count) {
    traceCanvas.lines.clear();
    drawReadingContent();
    int y = top + 4 - readingOffset;
    for (size_t index = 0; index < readingLines.size(); ++index) {
      const auto& line = readingLines[index];
      const bool drawn = std::any_of(traceCanvas.lines.begin(), traceCanvas.lines.end(), [&](const DrawnText& drawn) {
        return drawn.y == y && drawn.words == line.text.c_str();
      });
      if (drawn) {
        seen[index] = true;
        if (!capturedTranscript && line.heading && line.text == "What I heard") {
          snapshot(directory, "listen-transcript");
          capturedTranscript = true;
        }
      }
      y += line.height;
    }
    if (readingOffset == maxOffset) break;
    const int previous = readingOffset;
    swipe(bottom - 16, top + 9);
    assert(readingOffset > previous);
  }
  for (size_t index = 0; index < readingLines.size(); ++index) {
    const auto& line = readingLines[index];
    if (line.heading) inTranscript = line.text == "What I heard";
    if (inTranscript && line.text.length()) {
      assert(seen[index]);
      if (line.heading) continue;
      if (!readBack.empty()) readBack += ' ';
      readBack += line.text.c_str();
    }
  }
  assert(capturedTranscript && readBack == fullTranscript && readingOffset == maxOffset);
  snapshot(directory, "listen-delivery-bottom");
  swipe(bottom - 16, top + 9);
  assert(readingOffset == maxOffset);
  for (int count = 0; count < 20 && readingOffset; ++count) swipe(top + 9, bottom - 16);
  assert(readingOffset == 0);
}

int main(int argc, char** argv) {
  assert(argc == 3);
  const std::filesystem::path directory = argv[1];
  host::ttTouch = std::string_view(argv[2]) == "tt21100";
  setup();
  assert(fixedWords);
  assert(touchAddress == (host::ttTouch ? 0x24 : 0x5D));
  canvas = &traceCanvas;
  dirty = true;
  tick();
  assert(!hostReady && view == View::Home);
  snapshot(directory, "home-disconnected");

  JsonDocument ready;
  ready["state"] = "ready";
  ready["care_mode"] = true;
  ready["status"] = "Microphone muted. Use Quick words to speak.";
  const auto ranked = ready["quick_words"].to<JsonArray>();
  for (const char* word : {"too_loud", "break", "quiet_place", "headphones"}) ranked.add(word);
  deliver(ready);
  assert(hostReady && view == View::Home);
  dirty = true;
  tick();
  const auto pulseButton = button(Action::OpenPulse);
  for (const DrawnText& line : traceCanvas.lines) {
    if (line.x == 12 && line.y >= 25 && line.y < 49) {
      assert(line.x + line.width <= pulseButton.x || line.y >= pulseButton.y + pulseButton.h);
    }
  }
  assert(screenTextBetween(25, 49).find("Microphone muted. Use Quick words to speak.") != std::string::npos);
  ready["status"] = "";
  deliver(ready);
  snapshot(directory, "home");
  verifyScreenMirror();

  tap(Action::OpenPulse);
  assert(view == View::Pulse);
  JsonDocument pulse;
  pulse["state"] = "pulse_status";
  pulse["source"] = "Live heartrate";
  pulse["bpm"] = 74;
  pulse["baseline_bpm"] = 72;
  deliver(pulse);
  assert(pulseBpm == 74 && pulseBaseline == 72);
  snapshot(directory, "pulse-live");
  verifyScreenMirror();
  pulse["bpm"] = 0;
  pulse["status"] = "Adjust contact.";
  deliver(pulse);
  assert(pulseBpm == 0 && pulseBaseline == 72 && pulseStatus == "Adjust contact.");
  snapshot(directory, "pulse-adjust-contact");
  pulse["status"] = "Adjust fingertip contact";
  deliver(pulse);
  dirty = true;
  tick();
  assert(screenTextBetween(86, 142) == "Adjust fingertip contact");
  pulse["source"] = "";
  pulse["status"] = "Waiting for pulse samples";
  pulse["baseline_bpm"] = 0;
  deliver(pulse);
  dirty = true;
  tick();
  assert(screenTextBetween(55, 142) == "Waiting for pulse samples");
  assert(pulseBpm == 0 && pulseBaseline == 0);
  snapshot(directory, "pulse-waiting");
  tap(Action::Home);
  assert(view == View::Home);

  tap(Action::RecordThem);
  assert(view == View::Recording);
  snapshot(directory, "listen-recording");
  verifyScreenMirror();
  tap(Action::CancelClip);
  assert(view == View::Home);

  const uint32_t firstId = sendFixtureClip();
  snapshot(directory, "listen-processing");
  verifyScreenMirror();
  JsonDocument review = ready;
  const char* question = "Could you clarify which instructions we should complete before tomorrow morning?";
  const char* fullTranscript = "I put our red folder next to our library books before lunch. We can leave it there until "
                               "the end of the day. I will put the blue folder next to it and lock the library later. "
                               "This is the last line, final moon.";
  review["capture_id"] = firstId;
  review["draft_capture_id"] = firstId;
  review["capture_revision"] = 1;
  review["draft"] = question;
  review["draft_id"] = "test-review";
  review["listen_review"] = true;
  review["recorded"] = true;
  review["listen_tone"] = "Frustrated";
  review["listen_feedback"] = "The instructions changed twice.";
  review["feedback_source"] = "ai";
  review["transcript"] = fullTranscript;
  review["explanation"] = "The speaker paused after the first sentence. The final sentence was slower.";
  deliver(review);
  assert(view == View::ListenReview);
  dirty = true;
  tick();
  assert(screenTextBetween(0, readingTop()).find("Listen") != std::string::npos);
  assert(screenTextBetween(0, readingTop()).find("Frustrated") != std::string::npos);
  assert(screenTextBetween(0, readingTop()).find("AI suggestion") == std::string::npos);
  assert(screenTextBetween(readingTop(), readingBottom()).find(question) != std::string::npos);
  snapshot(directory, "listen-review");
  verifyScreenMirror();
  verifyScreenMirrorDuringScroll();
  verifyTranscriptScroll(fullTranscript, directory);
  tap(Action::Home);
  assert(view == View::Home);

  const uint32_t canceledId = sendFixtureClip();
  assert(canceledId != firstId);
  // Touch the center of the expected Cancel area directly.
  touch(true, 160, 201);
  touch(false, 160, 201);
  tick();
  assert(view == View::Home);
  assert(latestEvent("audio_cancel")["capture_id"] == canceledId);
  const uint32_t nextId = sendFixtureClip();
  assert(nextId != canceledId);
  review["capture_id"] = canceledId;
  review["draft_capture_id"] = canceledId;
  review["capture_revision"] = 2;
  review["draft_id"] = "late-review";
  deliver(review);
  assert(view == View::ListeningWork && waitingForCapture && draftId != "late-review");
  review["capture_id"] = nextId;
  review["draft_capture_id"] = nextId;
  review["capture_revision"] = 3;
  review["draft_id"] = "new-review";
  const char* longQuestion = "Which responsibilities, appointments, transportation and documentation expectations changed unexpectedly?";
  review["draft"] = longQuestion;
  review.remove("listen_tone");
  deliver(review);
  assert(view == View::ListenReview && draftId == "new-review");
  dirty = true;
  tick();
  assert(screenTextBetween(readingTop(), readingBottom()).find(longQuestion) != std::string::npos);
  assert(screenTextBetween(0, readingTop()).find("Matter-of-fact") != std::string::npos);
  snapshot(directory, "listen-long-question");
  tap(Action::Home);

  const uint32_t shortId = sendFixtureClip(Action::RecordThem, 1);
  assert(latestEvent("audio_end")["bytes"].as<uint32_t>() < sampleRate / 2);
  review["capture_id"] = shortId;
  review["draft_capture_id"] = shortId;
  review["capture_revision"] = 4;
  review["draft_id"] = "short-review";
  review["draft"] = "";
  review["transcript"] = "";
  review["listen_tone"] = "Matter-of-fact";
  review["listen_feedback"] = "Clip too short. Try again.";
  deliver(review);
  assert(view == View::ListenReview);
  assert(screenTextBetween(0, readingTop()).find("Matter-of-fact") == std::string::npos);
  assert(screenTextBetween(readingTop(), readingBottom()).find("Clip too short. Try again.") != std::string::npos);
  tap(Action::Home);

  const uint32_t composeId = sendFixtureClip(Action::RecordMe);
  review["capture_id"] = composeId;
  review["draft_capture_id"] = composeId;
  review["capture_revision"] = 5;
  review["draft_id"] = "my-words";
  review["listen_review"] = false;
  review["draft"] = "Please wait right now.";
  review["transcript"] = "Please wait right now.";
  review["listen_tone"] = "Urgent";
  deliver(review);
  assert(view == View::Draft);
  assert(screenTextBetween(0, readingTop()).find("Urgent") != std::string::npos);
  tap(Action::ConfirmShare);
  assert(view == View::Confirm);
  tap(Action::Draft);
  tap(Action::Home);
  ready["capture_revision"] = captureRevision;

  JsonDocument busyPrompt = ready;
  busyPrompt["checkin_id"] = "during-private-work";
  busyPrompt["checkin_text"] = "The room got louder.";
  busyPrompt["draft_id"] = "private-message";
  busyPrompt["draft"] = "Can I have a moment?";
  deliver(busyPrompt);
  assert(view == View::Home && draft == "Can I have a moment?");
  busyPrompt.remove("draft");
  busyPrompt.remove("draft_id");
  receiving = true;
  deliver(busyPrompt);
  assert(view == View::Home);
  deliver(ready);
  receiving = false;
  tap(Action::RecordThem);
  deliver(busyPrompt);
  assert(view == View::Recording);
  deliver(ready);
  tap(Action::CancelClip);
  assert(view == View::Home);

  ready["checkin_id"] = "sound-invitation";
  ready["checkin_text"] = "The room got louder.";
  deliver(ready);
  assert(view == View::QuickWords && attentionHighlight);
  assert(screenTextBetween(0, 55).find("The room got louder.") == std::string::npos);
  snapshot(directory, "check-in");
  tap(Action::DismissCheckIn);
  assert(view == View::Home);
  assert(latestEvent("care_dismiss")["checkin_id"] == "sound-invitation");
  ready.remove("checkin_id");
  ready.remove("checkin_text");
  deliver(ready);

  tap(Action::QuickWords);
  assert(view == View::QuickWords);
  const auto loud = button(Action::TooLoud);
  const int x = loud.x + loud.w / 2;
  const int y = loud.y + loud.h / 2;
  touch(true, x, y);
  const auto changed = ready["quick_words"].to<JsonArray>();
  for (const char* word : {"water", "break", "help", "okay"}) changed.add(word);
  deliver(ready);
  assert(actionAt(x, y) == Action::TooLoud);
  touch(false, x, y);
  tick();
  assert(view == View::QuickSpoken);
  assert(latestEvent("quick_speak")["key"] == "too_loud");
  assert(latestEvent("share").isNull());
  stopPlayback();
  tap(Action::QuickWords);
  snapshot(directory, "quick-words-fixed");
  verifyScreenMirror();
  tap(Action::AllWords);
  snapshot(directory, "all-words-first");
  verifyScreenMirror();
  tap(Action::NextWords);
  snapshot(directory, "all-words-last");
  verifyScreenMirror();
  const auto longLabel = button(Action::QuietPlace);
  dirty = true;
  tick();
  for (const char* word : {"Somewhere", "quiet"}) {
    const auto drawn = std::find_if(traceCanvas.lines.begin(), traceCanvas.lines.end(), [word](const DrawnText& line) {
      return line.words == word;
    });
    assert(drawn != traceCanvas.lines.end());
    assert(drawn->x >= longLabel.x && drawn->x + drawn->width <= longLabel.x + longLabel.w);
    assert(drawn->y >= longLabel.y && drawn->y + drawn->height <= longLabel.y + longLabel.h);
  }
  tap(Action::QuickWords);
  assert(fixedWords && view == View::QuickWords);
  const auto reranked = ready["quick_words"].to<JsonArray>();
  for (const char* word : {"headphones", "water", "okay", "break"}) reranked.add(word);
  deliver(ready);
  tap(Action::Home);
  tap(Action::QuickWords);
  assert(actionAt(50, 73) == Action::TooLoud && actionAt(200, 73) == Action::Break);
  assert(actionAt(50, 130) == Action::Space && actionAt(200, 130) == Action::Help);
  tap(Action::AllWords);
  tap(Action::FixedWords);
  assert(!fixedWords && view == View::QuickWords);
  assert(actionAt(50, 73) == Action::Headphones && actionAt(200, 73) == Action::Water);
  snapshot(directory, "quick-words");
  Preferences afterRestart;
  assert(afterRestart.begin("empath_words") && !afterRestart.getBool("fixed", true));

  // At the configured ±2 g range, a 16,384-count difference is 1 g.
  motionAddress = 0x68;
  const auto sampleMotion = [](int16_t x) {
    Wire.motionX = x;
    delay(20);
    reportMotion();
  };
  for (int i = 0; i < 50; ++i) sampleMotion(i % 2 ? 16384 : 0);
  assert(latestEvent("motion")["activity_mg"] == 1000);
  for (int i = 0; i < 25; ++i) sampleMotion(i % 2 ? 16384 : 0);
  sampleMotion(INT16_MIN);
  for (int i = 0; i < 49; ++i) sampleMotion(0);
  assert(latestEvent("motion")["activity_mg"] == 1000);
  sampleMotion(0);
  assert(latestEvent("motion")["activity_mg"] == 0);

  disconnect();
  tick();
  assert(view == View::Home && !hostReady);
  std::free(micPcm);
  std::free(speakerPcm);
  std::cout << argv[2] << " display, serial fixtures, and touchscreen scenarios passed\n";
}
