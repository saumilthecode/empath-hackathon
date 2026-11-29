#include <ArduinoJson.h>
#include <DHT.h>
#include <Preferences.h>
#include <mbedtls/base64.h>
#include <algorithm>
#include <vector>

#include "BoxHardware.h"
#include "BoxScreen.h"

constexpr size_t maxMicSamples = 8 * sampleRate;
constexpr size_t maxSpeakerSamples = 10 * sampleRate;
constexpr size_t framesPerTransfer = 192;
constexpr size_t serialLineLimit = 6144;
constexpr size_t screenPixelCount = size_t(screenWidth) * screenHeight;
constexpr size_t screenChunkBytes = 480;
constexpr uint32_t hostTimeoutMs = 8000;
constexpr uint32_t captureReplyTimeoutMs = 12000;
constexpr uint32_t phraseReplyTimeoutMs = 6000;
constexpr uint8_t pulsePin = 9;
constexpr uint8_t temperaturePin = 12;
constexpr uint8_t externalSoundPin = 10;
constexpr uint8_t externalThresholdPin = 11;
DHT roomClimate(temperaturePin, DHT11);
uint16_t* screenCopy = nullptr;
size_t screenPosition = screenPixelCount;
uint32_t screenSendingRevision = 0;
uint32_t screenContentRevision = 0;
uint32_t screenSendingContentRevision = 0;
uint32_t screenRequestedAfter = 0;
uint32_t screenView = 0;
bool screenRequested = false;

struct QuickPhrase {
  const char* label;
  const char* key;
  const char* spoken;
  Action action;
};

constexpr QuickPhrase quickPhrases[] = {
  {"Too loud", "too_loud", "It's too loud for me.", Action::TooLoud},
  {"Break", "break", "I need a break.", Action::Break},
  {"Space", "space", "I need some space.", Action::Space},
  {"Help", "help", "I need help.", Action::Help},
  {"Go home", "home", "I want to go home.", Action::GoHome},
  {"Water", "water", "I'd like some water.", Action::Water},
  {"Can't talk", "cant_talk", "I can't talk right now.", Action::CantTalk},
  {"I'm okay", "okay", "I'm okay.", Action::Okay},
  {"Somewhere quiet", "quiet_place", "Can we go somewhere quiet?", Action::QuietPlace},
  {"Headphones", "headphones", "Can I have my headphones?", Action::Headphones},
  {"More time", "more_time", "I need more time.", Action::MoreTime},
};
constexpr uint8_t wordCount = sizeof(quickPhrases) / sizeof(quickPhrases[0]);
constexpr uint8_t suggestedCount = 4;
uint8_t suggestedWords[suggestedCount] = {0, 1, 2, 3};
uint8_t openWords[suggestedCount] = {0, 1, 2, 3};
uint8_t openingSuggestion = 0;
Preferences wordPreferences;
bool fixedWords = true;
bool allWordsNext = false;
const QuickPhrase* spokenWord = nullptr;
bool attentionHighlight = false;
uint32_t attentionStarted = 0;
String shownCheckin;

String incoming;
String draft;
String draftId;
String transcript;
String explanation;
String listenFeedback;
String listenTone;
String checkinId;
String feedbackId;
String pulseStatus;
String pulseSource;
uint16_t pulseBpm = 0;
uint16_t pulseBaseline = 0;
bool recorded = false;
bool listenReview = false;
String hostStatus;
String localStatus;
View view = View::Home;
bool draftLossy = false;
bool dirty = true;
bool readingDirty = false;
bool hostReady = false;
bool careMode = false;
bool roomMonitoring = false;
uint32_t lastRoomCommand = 0;
uint32_t lastHostMs = 0;
bool waitingForPhrase = false;
uint32_t phraseRequestMs = 0;
Action startAction = Action::None;
bool wasTouched = false;
bool dragFromReading = false;
int dragStartY = 0;
int dragStartOffset = 0;

struct ReadingLine {
  String text;
  uint8_t height;
  bool heading;
  bool condensed = false;
};
std::vector<ReadingLine> readingLines;
int readingHeight = 0;
int readingOffset = 0;
bool readingLossy = false;

int16_t* micPcm = nullptr;
int16_t* speakerPcm = nullptr;
int16_t stereo[framesPerTransfer * 2];

bool composeClip = false;
size_t micSamples = 0;
uint16_t leftPeak = 0;
uint16_t rightPeak = 0;
size_t sendSample = 0;
bool sending = false;
bool waitingForCapture = false;
uint32_t captureRequestMs = 0;
uint32_t captureRevision = 0;
uint32_t captureSequence = 0;
uint32_t pendingCaptureId = 0;
uint32_t shownCaptureId = 0;
bool listenResultReady = false;
uint32_t recordStart = 0;
uint32_t recordWallMs = 0;
uint32_t readFaults = 0;
uint32_t lastSecond = 0;

bool expectAudio = false;
uint32_t lastAudioMs = 0;
enum class AudioRecord { None, Begin, Chunk, End };
AudioRecord lastAudioRecord = AudioRecord::None;
uint32_t nextAudioSequence = 0;
bool receiving = false;
size_t expectedAudioBytes = 0;
size_t speakerSamples = 0;
size_t playSample = 0;
bool playing = false;
uint32_t playbackEnd = 0;
String playbackText;

char lineBuffer[serialLineLimit];
size_t lineLength = 0;
bool skipLine = false;

void openView(View next, const char* status = "") {
  view = next;
  startAction = Action::None;
  dragFromReading = false;
  readingLines.clear();
  readingOffset = 0;
  readingDirty = false;
  localStatus = status;
  dirty = true;
}

bool sendJson(JsonDocument& message) {
  if (!Serial) return false;
  String line;
  serializeJson(message, line);
  line += '\n';
  return Serial.print(line) == line.length();
}

bool sendEvent(const char* event, const char* key = nullptr, const char* value = nullptr) {
  JsonDocument message;
  message["event"] = event;
  if (key) message[key] = value;
  return sendJson(message);
}

void sendReady() {
  JsonDocument message;
  message["event"] = "ready";
  message["touch"] = touchAddress;
  message["i2s"] = audioBusReady;
  message["speaker"] = speakerReady && speakerPcm;
  message["mic"] = microphoneReady && micPcm;
  message["muted"] = micIsMuted();
  if (motionAddress) message["motion"] = true;
  if (audioBusReady) message["room_monitor"] = true;
  message["environment"] = true;
  message["pulse"] = true;
  message["quick_words"] = true;
  message["screen_mirror"] = canvas != nullptr;
  message["screen_text"] = canvas != nullptr;
  sendJson(message);
}

void sendScreenChunk() {
  if (!hostReady || !careMode || !canvas || dirty || sending || receiving || Serial.availableForWrite() < 800) return;
  // Scrolling can keep drawing while USB sends a copy. A new screen cancels that copy.
  if (screenPosition < screenPixelCount && screenSendingContentRevision != screenContentRevision) {
    screenPosition = screenPixelCount;
    screenRequested = true;
  }
  if (screenPosition == screenPixelCount) {
    if (!screenRequested) return;
    screenRequested = false;
    JsonDocument status;
    status["event"] = "screen";
    status["view"] = screenView;
    status["revision"] = screenRevision;
    if (screenRequestedAfter == screenRevision) {
      status["current"] = true;
      sendJson(status);
      return;
    }
    if (!screenCopy) screenCopy = static_cast<uint16_t*>(ps_malloc(screenPixelCount * sizeof(uint16_t)));
    if (!screenCopy) return;
    status["content"] = screenContentRevision;
    std::stable_sort(screenLines.begin(), screenLines.end(), [](const ScreenTextLine& left, const ScreenTextLine& right) {
      return left.y < right.y;
    });
    const auto words = status["words"].to<JsonArray>();
    for (const auto& line : screenLines) words.add(line.text.c_str());
    const auto controls = status["controls"].to<JsonArray>();
    for (const auto& control : screenControls) {
      const auto item = controls.add<JsonArray>();
      item.add(control.label);
      item.add(control.enabled);
    }
    if (!sendJson(status)) return;
    memcpy(screenCopy, canvas->getBuffer(), screenPixelCount * sizeof(uint16_t));
    screenSendingRevision = screenRevision;
    screenSendingContentRevision = screenContentRevision;
    screenPosition = 0;
  }
  unsigned char runs[screenChunkBytes];
  size_t bytes = 0;
  size_t cursor = screenPosition;
  const size_t stop = min(screenPixelCount, cursor + size_t(8192));
  while (cursor < stop && bytes < sizeof(runs)) {
    const uint16_t color = screenCopy[cursor++];
    uint8_t count = 1;
    while (cursor < stop && count < 255 && screenCopy[cursor] == color) {
      ++cursor;
      ++count;
    }
    runs[bytes++] = count;
    runs[bytes++] = uint8_t(color);
    runs[bytes++] = uint8_t(color >> 8);
  }
  unsigned char encoded[4 * ((screenChunkBytes + 2) / 3) + 1];
  size_t encodedLength = 0;
  if (mbedtls_base64_encode(encoded, sizeof(encoded), &encodedLength, runs, bytes) != 0) {
    screenPosition = screenPixelCount;
    return;
  }
  JsonDocument message;
  message["event"] = "screen";
  message["view"] = screenView;
  message["revision"] = screenSendingRevision;
  message["offset"] = screenPosition;
  message["runs"] = reinterpret_cast<const char*>(encoded);
  screenPosition = sendJson(message) ? cursor : screenPixelCount;
  if (screenPosition == screenPixelCount) screenRequested = false;
}

void audioDiagnostic(const char* stage) {
  JsonDocument message;
  message["event"] = "diagnostic";
  message["stage"] = stage;
  message["pcm_bytes"] = speakerSamples * 2;
  message["tx_bytes"] = playSample * 4;
  sendJson(message);
}

bool micAvailable() {
  return audioBusReady && micPcm;
}

void stopPlayback() {
  digitalWrite(ampEnable, LOW);
  if (speakerPcm && speakerSamples) memset(speakerPcm, 0, speakerSamples * sizeof(int16_t));
  playing = false;
  receiving = false;
  expectAudio = false;
  speakerSamples = 0;
  playSample = 0;
  playbackEnd = 0;
  playbackText = "";
  dirty = true;
}

void clearMic() {
  if (micPcm && micSamples) memset(micPcm, 0, micSamples * sizeof(int16_t));
  micSamples = 0;
  leftPeak = 0;
  rightPeak = 0;
  sendSample = 0;
  sending = false;
  recordWallMs = 0;
  readFaults = 0;
  memset(stereo, 0, sizeof(stereo));
}

void clearReview() {
  draft = "";
  draftId = "";
  transcript = "";
  explanation = "";
  listenFeedback = "";
  listenTone = "";
  recorded = false;
  listenReview = false;
  shownCaptureId = 0;
}

void cancelCapture(const char* status) {
  if (pendingCaptureId) {
    JsonDocument message;
    message["event"] = "audio_cancel";
    message["capture_id"] = pendingCaptureId;
    sendJson(message);
    if (shownCaptureId == pendingCaptureId) clearReview();
  }
  pendingCaptureId = 0;
  listenResultReady = false;
  waitingForCapture = false;
  clearMic();
  shownCheckin = checkinId;
  openView(View::Home, status);
}

void disconnect() {
  hostReady = false;
  careMode = false;
  roomMonitoring = false;
  screenRequested = false;
  screenPosition = screenPixelCount;
  screenView = 0;
  free(screenCopy);
  screenCopy = nullptr;
  checkinId = "";
  feedbackId = "";
  pulseSource = "";
  pulseStatus = "";
  pulseBpm = pulseBaseline = 0;
  shownCheckin = "";
  for (uint8_t i = 0; i < suggestedCount; ++i) suggestedWords[i] = i;
  attentionHighlight = false;
  spokenWord = nullptr;
  incoming = "";
  clearReview();
  hostStatus = "";
  clearMic();
  waitingForCapture = false;
  pendingCaptureId = 0;
  listenResultReady = false;
  waitingForPhrase = false;
  captureRevision = 0;
  stopPlayback();
  nextAudioSequence = 0;
  lastAudioRecord = AudioRecord::None;
  openView(View::Home);
}

bool isReading() {
  return view == View::Incoming || view == View::Draft || view == View::Source ||
         view == View::Explanation || view == View::ListenReview;
}

int readingTop() {
  return view == View::ListenReview ? 64 : 40;
}

int readingBottom() {
  return view == View::ListenReview ? 184 : 145;
}

void appendReading(const char* heading, const String& value, bool shortQuestion = false) {
  if (!value.length()) return;
  if (heading) {
    rememberScreenText(heading, readingTop());
    readingLines.push_back({heading, 18, true});
    readingHeight += 18;
  }
  const auto text = screenText(value, &readingLossy);
  rememberScreenText(text, readingTop());
  const bool condensed = shortQuestion && countTextLines(text.c_str(), text.length(), reviewColumns) > 5;
  const uint8_t columns = condensed ? 2 * reviewColumns : reviewColumns;
  const uint8_t lineHeight = shortQuestion ? 19 : 22;
  for (size_t start = 0; start < text.length();) {
    const auto line = nextTextLine(text.c_str(), text.length(), start, columns);
    readingLines.push_back({text.substring(start, line.end), lineHeight, false, condensed});
    readingHeight += lineHeight;
    start = line.next;
  }
  readingLines.push_back({"", 8, false});
  readingHeight += 8;
}

void drawReadingContent() {
  const int top = readingTop();
  const int bottom = readingBottom();
  const int height = bottom - top;
  canvas->fillRect(0, top, screenWidth, height, cream);
  int y = top + 4 - readingOffset;
  for (size_t index = 0; index < readingLines.size(); ++index) {
    const auto& line = readingLines[index];
    if (y >= bottom) break;
    const bool bottomHeading = line.heading && y + line.height + 16 > bottom;
    if (y >= top && y + (line.heading ? 8 : 16) <= bottom && !bottomHeading) {
      textAt(line.text, 12, y, line.heading ? 1 : 2, line.heading ? muted : forest, line.condensed, false);
    }
    y += line.height;
  }
  if (readingHeight > height) {
    const int thumb = max(16, height * height / readingHeight);
    const int position = readingOffset * (height - thumb) / (readingHeight - height);
    canvas->fillRoundRect(310, top, 4, height, 2, faded);
    canvas->fillRoundRect(310, top + position, 4, thumb, 2, muted);
  }
}

void drawReading() {
  const bool reviewing = view == View::Draft;
  const bool source = view == View::Source;
  const bool note = view == View::Explanation;
  const bool listening = view == View::ListenReview;
  const String tone = !transcript.length() ? String("") :
                      listenTone.length() ? screenText(listenTone) : String("Matter-of-fact");
  readingLines.clear();
  readingHeight = 4;
  readingLossy = false;
  if (listening && !transcript.length()) {
    appendReading(nullptr, listenFeedback.length() ? listenFeedback : hostStatus);
  } else if (listening) {
    appendReading("You could ask", draft, true);
    appendReading("What I heard", transcript);
    appendReading("What it might mean", listenFeedback);
    appendReading("How it sounded", explanation);
  } else {
    const String& body = reviewing ? draft : source ? transcript : note ? explanation : incoming;
    appendReading(nullptr, source && !body.length() ? hostStatus : body);
  }
  drawReadingContent();
  canvas->fillRect(0, 0, screenWidth, readingTop(), cream);
  canvas->fillRect(0, readingBottom(), screenWidth, screenHeight - readingBottom(), cream);
  if (listening) {
    textAt("Listen", 12, 12, 2);
    textAt(tone, 12, 32, 2, forest, tone.length() > reviewColumns);
    const String hint = expectAudio ? "Preparing audio..." : localStatus.length() ? localStatus :
                        readingLossy ? "Some characters can't show here." :
                        readingHeight > readingBottom() - readingTop() ? "Swipe for words and details" : "";
    textAt(hint.substring(0, 48), 12, 52, 1, muted);
    drawButton("Back", 12, 188, 72, 46, Action::Home);
    drawButton("Quick words", 90, 188, 104, 46, Action::QuickWords);
    drawButton("Ask aloud", 200, 188, 108, 46,
               draft.length() && speakerReady && !expectAudio ? Action::AskAloud : Action::None, true);
    return;
  }
  textAt(reviewing ? "Review private draft" : note ? "Explanation" :
         view == View::Incoming && careMode ? "Caregiver reply" :
         source && recorded ? "Recorded words" : "Original words", 12, 10, 2);
  textAt(recorded && (reviewing || source || note) ? tone :
         readingLossy ? "Read exact text on the Mac." : readingHeight > readingBottom() - readingTop() ?
         "Swipe to read" : "", 12, 30, 1, muted);
  const Action firstBack = source && draft.length() ? Action::Draft : note && transcript.length() ? Action::Source :
                           view == View::Incoming && careMode && feedbackId.length() ? Action::OpenFeedback : Action::Home;
  drawButton("Back", 12, 146, 144, 40, firstBack);
  if (reviewing) {
    drawButton("Review & send", 164, 146, 144, 40,
               draft.length() && draftId.length() && !draftLossy &&
               readingOffset == clampReadingScroll(readingHeight, readingHeight, readingBottom() - readingTop())
               ? Action::ConfirmShare : Action::None, true);
  } else if (view == View::Incoming) {
    drawButton("Hear aloud", 164, 146, 144, 40,
               speakerReady && speakerPcm && incoming.length() && !expectAudio ? Action::HearIncoming : Action::None, true);
  }

  if (reviewing && transcript.length()) {
    drawButton("Original", 12, 192, 144, 42, Action::Source);
    drawButton("Discard draft", 164, 192, 144, 42, Action::Discard);
  } else if (reviewing) {
    drawButton("Discard draft", 12, 192, 296, 42, Action::Discard);
  } else if (source && explanation.length()) {
    const bool canDismiss = !draft.length() && draftId.length();
    drawButton("Explanation", 12, 192, canDismiss ? 144 : 296, 42, Action::Explain);
    if (canDismiss) drawButton("Dismiss", 164, 192, 144, 42, Action::Discard);
  } else if ((source || note) && !draft.length() && draftId.length()) {
    drawButton("Dismiss", 12, 192, 296, 42, Action::Discard);
  } else {
    drawButton(careMode ? "Quick words" : "Back to EMpath", 12, 192, 296, 42,
               careMode ? Action::QuickWords : Action::Home);
  }
}

void drawCareHome(const String& status) {
  textAt("EMpath", 12, 10, 2);
  if (roomMonitoring) textAt(micIsMuted() ? "Mic muted" : "Room mic on", 118, 14, 1, muted);
  if (hostReady) drawButton("Pulse", 224, 4, 84, 40, Action::OpenPulse);
  const bool busy = !hostReady || sending || waitingForCapture || expectAudio;
  const Action listenAction = micAvailable() && !busy ? Action::RecordThem : Action::None;
  canvas->fillRoundRect(12, 49, 296, 62, 10, listenAction == Action::None ? faded : listenButton);
  textAt("Listen", 24, 68, 3, listenAction == Action::None ? muted : white, false, false);
  screenControls.push_back({"Listen", listenAction != Action::None});
  addButton(12, 49, 296, 62, listenAction);
  canvas->fillRoundRect(12, 118, 296, 62, 10, busy ? faded : quickBackground);
  textAt("Quick words", 24, 137, 3, busy ? muted : quickLight, false, false);
  screenControls.push_back({"Quick words", !busy});
  addButton(12, 118, 296, 62, busy ? Action::None : Action::QuickWords);

  const String homeStatus = screenText(hostReady ? status : "Connect the turtle on the Mac.");
  const uint8_t statusColumns = hostReady ? 34 : 48;
  const auto firstLine = nextTextLine(homeStatus.c_str(), homeStatus.length(), 0, statusColumns);
  const bool twoLines = firstLine.next < homeStatus.length();
  textAt(homeStatus.substring(0, firstLine.end), 12, twoLines ? 28 : 34, 1, muted);
  if (twoLines) {
    const auto secondLine = nextTextLine(homeStatus.c_str(), homeStatus.length(), firstLine.next, statusColumns);
    textAt(homeStatus.substring(firstLine.next, secondLine.end), 12, 39, 1, muted);
  }
  const bool review = draftId.length() && (draft.length() || transcript.length() || recorded);
  const Action reviewAction = listenReview ? Action::ListenReview : draft.length() ? Action::Draft : Action::Source;
  const char* reviewLabel = listenReview ? "Last listen" : recorded && !draft.length() ? "Last recording" : "Read draft";
  const bool second = review || incoming.length();
  drawButton(review ? reviewLabel : "My words",
             12, 188, second ? 144 : 296, 46, busy ? Action::None : review ? reviewAction : Action::RecordMe);
  if (second) {
    drawButton(feedbackId.length() ? "Feedback" : incoming.length() ? "Reply" : "My words",
               164, 188, 144, 46, busy ? Action::None :
               feedbackId.length() ? Action::OpenFeedback : incoming.length() ? Action::Incoming : Action::RecordMe);
  }
}

void openQuickWords(bool prompt = false) {
  for (uint8_t i = 0; i < suggestedCount; ++i) openWords[i] = fixedWords ? i : suggestedWords[i];
  openingSuggestion = suggestedWords[0];
  if (prompt) {
    shownCheckin = checkinId;
    attentionHighlight = true;
    attentionStarted = millis();
  }
  openView(View::QuickWords);
}

void drawQuickWords() {
  const bool all = view == View::AllWords;
  const bool invited = !all && checkinId.length() && shownCheckin == checkinId;
  canvas->fillScreen(quickBackground);
  textAt(all ? "All words" : invited ? "What do you need?" : "Quick words", 12, 12, 2, quickLight);
  if (all) {
    drawWordButton(fixedWords ? "Use suggestions" : "Use fixed order", 206, 6, 102, 32, Action::FixedWords);
  } else {
    textAt("Tap a word to speak.", 12, 36, 1, quickLight);
  }
  const uint8_t first = all && allWordsNext ? 6 : 0;
  const uint8_t count = all ? min(uint8_t(6), uint8_t(wordCount - first)) : suggestedCount;
  for (uint8_t i = 0; i < count; ++i) {
    const uint8_t index = all ? first + i : openWords[i];
    const auto& phrase = quickPhrases[index];
    drawWordButton(phrase.label, 12 + (i % 2) * 152, (all ? 45 : 55) + (i / 2) * (all ? 47 : 56),
                   144, all ? 43 : 50, phrase.action, invited && fixedWords && index == openingSuggestion);
  }
  drawWordButton(invited ? "Not now" : "Back", 12, 190, 144, 44,
                 invited ? Action::DismissCheckIn : all ? Action::QuickWords : Action::Home);
  drawWordButton(all ? (allWordsNext ? "First words" : "More words") : "All words", 164, 190, 144, 44,
                 all ? (allWordsNext ? Action::PriorWords : Action::NextWords) : Action::AllWords);
  if (invited && attentionHighlight) {
    canvas->drawRoundRect(1, 1, 318, 238, 10, quickHalo);
    canvas->drawRoundRect(2, 2, 316, 236, 9, quickHalo);
  }
}

void drawScreen() {
  if (!canvas) return;
  screenLines.clear();
  screenControls.clear();
  buttonCount = 0;
  canvas->fillScreen(cream);
  const String status = localStatus.length() ? localStatus : hostStatus;

  if (playing) {
    textAt("Reading aloud", 12, 12, 2);
    const String sample = screenText(playbackText);
    if (drawWrapped(sample, 0, 5, true, 43) < sample.length()) {
      textAt("Open the review to read the full text.", 12, 150, 1, muted);
    }
    drawButton("Stop", 12, 174, 296, 54, Action::StopSound, true);
  } else if (view == View::Home && (careMode || !hostReady)) {
    drawCareHome(status);
  } else if (view == View::Home) {
    textAt("EMpath", 12, 6, 2);
    if (roomMonitoring) textAt("Room level on", 226, 10, 1, muted);
    const String homeStatus = waitingForCapture ? "Transcribing on the Mac..."
      : sending ? "Sending clip to the Mac..."
      : waitingForPhrase ? "Preparing your private draft..." : status;
    textAt(hostReady ? screenText(homeStatus).substring(0, 46) : "Connect EMpath on the Mac.", 12, 26, 1, muted);
    canvas->fillRoundRect(12, 39, 296, 53, 6, faded);
    const bool hasDraft = draft.length();
    const bool hasPrivateReview = transcript.length() || explanation.length();
    const bool preparingDraft = waitingForCapture || sending || waitingForPhrase;
    textAt(hasDraft ? "Private draft" : hasPrivateReview ? "Private review" : "Latest words", 22, 44, 1, muted);
    const String& summary = hasDraft ? draft : explanation.length() ? explanation :
                            hasPrivateReview ? transcript : incoming;
    if (summary.length()) drawWrapped(screenText(summary), 0, 2, true, 55, 22, 22, 17);
    else textAt("No words yet", 22, 55, 2);
    const Action previewAction = hasDraft ? Action::Draft : transcript.length() ? Action::Source :
                                 explanation.length() ? Action::Explain : Action::Incoming;
    drawButton(hasDraft ? "Review draft" : hasPrivateReview ? "Review words" : "Read words", 12, 95, 144, 44,
               hostReady && !preparingDraft && summary.length() ? previewAction : Action::None, hasDraft || hasPrivateReview);
    drawButton("Clarify", 164, 95, 144, 44,
               hostReady && !preparingDraft && incoming.length() ? Action::Clarify : Action::None);
    drawButton("Quick words", 12, 143, 296, 44,
               hostReady && !preparingDraft && !expectAudio ? Action::QuickWords : Action::None, !hasDraft);
    drawButton("Use mic", 12, 191, 144, 44,
               hostReady && micAvailable() && !preparingDraft ? Action::Mic : Action::None);
    drawButton("Hear aloud", 164, 191, 144, 44,
               hostReady && speakerReady && speakerPcm && (hasDraft || (!hasPrivateReview && incoming.length())) &&
                   !expectAudio && !preparingDraft
               ? (hasDraft ? Action::HearDraft : Action::HearIncoming) : Action::None);
    if (touchAddress == 0) textAt("Touch controller unavailable.", 12, 26, 1, warning);
  } else if (isReading()) {
    drawReading();
  } else if (view == View::Confirm) {
    textAt("Share this draft?", 12, 12, 2);
    drawWrapped(careMode ? "Your caregiver will see these words." : "Your partner will see these words.", 0, 2, true, 65);
    drawButton("Back", 12, 174, 144, 54, Action::Draft);
    drawButton("Share", 164, 174, 144, 54, Action::Share, true);
  } else if (view == View::ConfirmPlayback) {
    textAt("Play draft aloud?", 12, 12, 2);
    drawButton("Back", 12, 174, 144, 54, Action::Home);
    drawButton("Play", 164, 174, 144, 54, Action::PlayDraft, true);
  } else if (careMode && (view == View::QuickWords || view == View::AllWords)) {
    drawQuickWords();
  } else if (view == View::QuickWords) {
    textAt("Quick words", 12, 12, 2);
    drawButton("Back", 216, 7, 92, 43, Action::Home);
    constexpr uint8_t legacyWords[] = {0, 10, 1, 5, 3, 7};
    for (size_t i = 0; i < sizeof(legacyWords); ++i) {
      const auto& phrase = quickPhrases[legacyWords[i]];
      drawButton(phrase.label, 12 + (i % 2) * 152, 57 + (i / 2) * 58, 144, 52, phrase.action);
    }
  } else if (view == View::QuickSpoken && spokenWord) {
    textAt(expectAudio ? "Getting your words ready" : "Your words", 12, 12, 2);
    drawWrapped(spokenWord->spoken, 0, 3, true, 52);
    textAt(screenText(localStatus).substring(0, 48), 12, 128, 1, muted);
    drawButton("Quick words", 12, 143, 296, 42, expectAudio ? Action::None : Action::QuickWords);
    drawButton("Say again", 12, 191, 144, 43, expectAudio ? Action::None : Action::SayAgain);
    drawButton("Share to Mac", 164, 191, 144, 43,
               !expectAudio && draft == spokenWord->spoken && draftId.length() ? Action::ConfirmShare : Action::None);
  } else if (view == View::Feedback) {
    textAt("Did that help?", 12, 12, 2);
    drawButton("Back", 232, 8, 76, 32, Action::Home);
    textAt("Your caregiver's reply", 12, 39, 1, muted);
    const String sample = screenText(incoming);
    drawWrapped(sample, 0, 3, true, 55);
    drawButton("Read reply", 12, 117, 144, 44, Action::Incoming);
    drawButton("Hear reply", 164, 117, 144, 44,
               speakerReady && speakerPcm && incoming.length() && !expectAudio ? Action::HearIncoming : Action::None);
    drawButton("Still need help", 12, 174, 144, 54, Action::FeedbackMore);
    drawButton("That helped", 164, 174, 144, 54, Action::FeedbackHelped, true);
  } else if (view == View::MicOptions) {
    textAt("Use the mic", 12, 12, 2);
    textAt(status.length() ? screenText(status).substring(0, 46) : "Whose words are you recording?", 12, 43, 1, muted);
    drawButton("My words", 12, 78, 296, 57, Action::RecordMe, true);
    drawButton("Their words", 12, 143, 296, 56, Action::RecordThem);
    drawButton("Back", 12, 205, 296, 28, Action::Home);
  } else if (view == View::Recording) {
    const bool listening = careMode && !composeClip;
    textAt(listening ? "Listening" : "Recording", 12, 12, 2, warning);
    textAt(listening ? "Speak near the turtle." : composeClip ? "Help me say it" : "Make it clearer", 12, 56, 2);
    textAt(String(micSamples / sampleRate) + " / 8 seconds", 12, 88, 2);
    drawButton("Cancel", 12, 174, 144, 54, Action::CancelClip);
    drawButton(listening ? "Done" : "Stop", 164, 174, 144, 54, Action::StopCapture, true);
  } else if (view == View::ListeningWork) {
    textAt(sending ? "Sending to the Mac..." : "Finding the words...", 12, 12, 2);
    drawButton("Cancel", 12, 174, 296, 54, Action::CancelClip);
  } else if (view == View::Pulse) {
    textAt("Pulse", 12, 12, 2);
    if (pulseSource.length()) textAt(screenText(pulseSource).substring(0, 24), 12, 55, 2);
    if (pulseBpm) textAt(String(pulseBpm) + " BPM", 12, 90, 3);
    else drawWrapped(pulseStatus.length() ? screenText(pulseStatus) : String("Waiting for pulse samples"),
                     0, 2, true, pulseSource.length() ? 86 : 55);
    if (pulseBaseline) textAt("Baseline " + String(pulseBaseline) + " BPM", 12, 143, 2);
    drawButton("Back", 12, 174, 296, 54, Action::Home);
  } else if (view == View::Clip) {
    textAt("Use recording?", 12, 12, 2);
    textAt("The clip goes to the Mac", 12, 65, 2);
    textAt("for a private preview.", 12, 89, 2);
    drawButton("Discard", 12, 174, 144, 54, Action::CancelClip);
    drawButton("Use clip", 164, 174, 144, 54, Action::UseClip, true);
  }

  flushDisplayRows(0, screenHeight);
  if (++screenContentRevision == 0) ++screenContentRevision;
  readingDirty = false;
  dirty = false;
}

void beginRecording(bool compose) {
  if (!micAvailable() || expectAudio || sending || waitingForCapture) return;
  if (micIsMuted()) {
    openView(careMode ? View::Home : View::MicOptions, "Unmute the BOX-3 to record.");
    return;
  }
  if (!microphoneReady) initializeMicrophone();
  if (!microphoneReady) {
    openView(careMode ? View::Home : View::MicOptions, "Microphone unavailable.");
    return;
  }
  clearMic();
  // Flush earlier I2S DMA frames before recording begins.
  for (int i = 0; i < 10; ++i) {
    audioBus.readBytes(reinterpret_cast<char*>(stereo), sizeof(stereo));
  }
  if (!hostReady) return;
  composeClip = compose;
  lastSecond = 0;
  recordStart = millis();
  openView(View::Recording);
}

void sendRecording();

void stopRecording() {
  recordWallMs = millis() - recordStart;
  if (careMode && !composeClip) sendRecording();
  else openView(View::Clip);
}

void advanceCapture() {
  if (micIsMuted()) {
    clearMic();
    openView(View::Home, "Microphone muted. Clip discarded.");
    return;
  }
  const size_t remaining = maxMicSamples - micSamples;
  const size_t reading = min(remaining, framesPerTransfer);
  constexpr size_t bytesPerFrame = 2 * sizeof(int16_t);
  size_t bytes = 0;
  // The driver can return usable samples alongside a timeout.
  const auto result = i2s_channel_read(audioBus.rxChan(), stereo, reading * bytesPerFrame, &bytes, 24);
  if (result != ESP_OK || bytes % bytesPerFrame) ++readFaults;
  for (size_t frame = 0; frame < bytes / bytesPerFrame; ++frame) {
    const int16_t left = stereo[2 * frame];
    const int16_t right = stereo[2 * frame + 1];
    leftPeak = max(leftPeak, uint16_t(abs(int(left))));
    rightPeak = max(rightPeak, uint16_t(abs(int(right))));
    micPcm[micSamples++] = right;
  }
  const auto seconds = micSamples / sampleRate;
  if (seconds != lastSecond) {
    lastSecond = seconds;
    dirty = true;
  }
  if (micSamples == maxMicSamples || millis() - recordStart >= 8200) stopRecording();
}

void sendRecording() {
  if (!micSamples) {
    clearMic();
    openView(View::Home, "Try a slightly longer clip.");
    return;
  }
  JsonDocument message;
  message["event"] = "audio_begin";
  message["mode"] = composeClip ? "compose" : "clarify";
  message["rate"] = sampleRate;
  if (++captureSequence == 0) ++captureSequence;
  message["capture_id"] = captureSequence;
  if (!sendJson(message)) {
    clearMic();
    openView(View::Home, "USB sending failed. Try again.");
    return;
  }
  pendingCaptureId = captureSequence;
  sending = true;
  captureRequestMs = millis();
  openView(View::ListeningWork);
}

void advanceUpload() {
  constexpr size_t chunkSamples = 256;
  if (sendSample == micSamples) {
    JsonDocument metric;
    metric["event"] = "diagnostic";
    metric["stage"] = "clip_sent";
    metric["pcm_bytes"] = micSamples * 2;
    metric["left_peak"] = leftPeak;
    metric["right_peak"] = rightPeak;
    metric["wall_ms"] = recordWallMs;
    metric["read_faults"] = readFaults;
    sendJson(metric);
    JsonDocument done;
    done["event"] = "audio_end";
    done["bytes"] = micSamples * 2;
    done["capture_id"] = pendingCaptureId;
    waitingForCapture = sendJson(done);
    clearMic();
    captureRequestMs = millis();
    if (!waitingForCapture) cancelCapture("USB sending failed. Try again.");
    dirty = true;
    return;
  }
  const size_t samples = min(chunkSamples, micSamples - sendSample);
  unsigned char encoded[4 * ((chunkSamples * 2 + 2) / 3) + 1];
  size_t encodedLength = 0;
  if (mbedtls_base64_encode(encoded, sizeof(encoded), &encodedLength,
                            reinterpret_cast<unsigned char*>(micPcm + sendSample), samples * 2) == 0) {
    Serial.printf("{\"event\":\"audio_chunk\",\"pcm\":\"%s\"}\n", encoded);
    sendSample += samples;
  }
}

void advancePlayback() {
  if (playSample >= speakerSamples) {
    if (!playbackEnd) playbackEnd = millis() + 120;  // drain I2S DMA
    if (int32_t(millis() - playbackEnd) >= 0) {
      audioDiagnostic("playback_finished");
      stopPlayback();
      localStatus = "Reading complete.";
    }
    return;
  }
  const size_t frames = min(framesPerTransfer, speakerSamples - playSample);
  for (size_t frame = 0; frame < frames; ++frame) {
    stereo[2 * frame] = stereo[2 * frame + 1] = speakerPcm[playSample + frame];
  }
  const size_t written = audioBus.write(stereo, frames * 4);
  playSample += written / 4;
  if (!written) {
    audioDiagnostic("playback_write_failed");
    stopPlayback();
    localStatus = "Speaker write failed.";
  }
}

void acknowledgeAudio(uint32_t sequence) {
  lastAudioMs = millis();
  JsonDocument message;
  message["event"] = "audio_ack";
  message["seq"] = sequence;
  sendJson(message);
}

void acceptAudio(uint32_t sequence, AudioRecord kind) {
  nextAudioSequence = sequence + 1;
  lastAudioRecord = kind;
  acknowledgeAudio(sequence);
}

void onAudio(JsonDocument& message) {
  if (!message["seq"].is<uint32_t>()) return;
  const uint32_t sequence = message["seq"];
  const char* kind = message["audio"] | "";
  AudioRecord record = AudioRecord::None;
  if (!strcmp(kind, "begin")) record = AudioRecord::Begin;
  else if (!strcmp(kind, "chunk")) record = AudioRecord::Chunk;
  else if (!strcmp(kind, "end")) record = AudioRecord::End;
  if (record == AudioRecord::None) return;
  // The final acknowledgement can be retried while playing or after playback.
  if (nextAudioSequence && sequence == nextAudioSequence - 1 && record == lastAudioRecord) {
    acknowledgeAudio(sequence);
    return;
  }
  if (!expectAudio || !speakerPcm || !speakerReady || sequence != nextAudioSequence) return;

  if (record == AudioRecord::Begin && sequence == 0) {
    expectedAudioBytes = message["bytes"] | size_t(0);
    receiving = message["rate"] == sampleRate && expectedAudioBytes % 2 == 0 &&
                expectedAudioBytes <= maxSpeakerSamples * 2;
    speakerSamples = 0;
    if (receiving) acceptAudio(sequence, record);
    audioDiagnostic(receiving ? "playback_receiving" : "playback_header_rejected");
  } else if (record == AudioRecord::Chunk && receiving) {
    const char* encoded = message["pcm"] | "";
    unsigned char chunk[1024];
    size_t length = 0;
    const int result = mbedtls_base64_decode(chunk, sizeof(chunk), &length,
                                             reinterpret_cast<const unsigned char*>(encoded), strlen(encoded));
    const size_t combinedBytes = speakerSamples * 2 + length;
    if (result || length == 0 || (length % 2) || combinedBytes > maxSpeakerSamples * 2 ||
        (expectedAudioBytes && combinedBytes > expectedAudioBytes)) {
      audioDiagnostic("playback_chunk_rejected");
      return;
    }
    memcpy(speakerPcm + speakerSamples, chunk, length);
    speakerSamples += length / 2;
    acceptAudio(sequence, record);
  } else if (record == AudioRecord::End && receiving) {
    if (receiving && speakerSamples && (!expectedAudioBytes || expectedAudioBytes == speakerSamples * 2)) {
      receiving = false;
      expectAudio = false;
      playing = true;
      playSample = 0;
      playbackEnd = 0;
      acceptAudio(sequence, record);
      digitalWrite(ampEnable, HIGH);
      audioDiagnostic("playback_started");
      dirty = true;
    } else {
      audioDiagnostic("playback_length_mismatch");
      stopPlayback();
      localStatus = "Audio was incomplete. Try again.";
    }
  }
}

void preparePlayback(const String& words) {
  playbackText = words;
  nextAudioSequence = 0;
  lastAudioRecord = AudioRecord::None;
  expectAudio = true;
  lastAudioMs = millis();
  localStatus = "Preparing audio...";
  dirty = true;
}

void requestPlayback(const char* target, bool stay = false) {
  if (expectAudio || playing) return;
  const String& words = !strcmp(target, "draft") ? draft : incoming;
  if (!words.length()) return;
  if (sendEvent("hear", "target", target)) {
    if (!stay) openView(View::Home);
    preparePlayback(words);
  }
}

void speakQuickWord(const QuickPhrase& word) {
  if (expectAudio || playing) return;
  spokenWord = &word;
  openView(View::QuickSpoken);
  if (!speakerReady || !speakerPcm) {
    localStatus = "Speaker unavailable.";
  } else if (sendEvent("quick_speak", "key", word.key)) {
    preparePlayback(word.spoken);
  } else {
    localStatus = "Reconnect the turtle on the Mac.";
  }
}

void activate(Action action) {
  if (action == Action::None) return;
  if (action == Action::StopSound) {
    stopPlayback();
    return;
  }
  if (!hostReady) return;
  if (view == View::QuickWords || view == View::AllWords) {
    for (const auto& phrase : quickPhrases) {
      if (action != phrase.action) continue;
      if (careMode) {
        speakQuickWord(phrase);
      } else {
        waitingForPhrase = sendEvent("phrase", "key", phrase.key);
        phraseRequestMs = millis();
        openView(View::Home, waitingForPhrase ? "" : "USB sending failed. Try again.");
      }
      return;
    }
  }
  switch (action) {
    case Action::Home: openView(View::Home); break;
    case Action::OpenPulse: openView(View::Pulse); break;
    case Action::Incoming: openView(View::Incoming); break;
    case Action::Draft: openView(View::Draft); break;
    case Action::Source: openView(View::Source); break;
    case Action::Explain: openView(View::Explanation); break;
    case Action::ListenReview: openView(View::ListenReview); break;
    case Action::AskAloud: requestPlayback("draft", true); break;
    case Action::Clarify: sendEvent("clarify"); openView(View::Home, "Checking the words..."); break;
    case Action::QuickWords: openQuickWords(); break;
    case Action::AllWords:
      allWordsNext = false;
      openView(View::AllWords);
      break;
    case Action::PriorWords:
    case Action::NextWords:
      allWordsNext = action == Action::NextWords;
      dirty = true;
      break;
    case Action::FixedWords:
      fixedWords = !fixedWords;
      wordPreferences.putBool("fixed", fixedWords);
      openQuickWords();
      break;
    case Action::SayAgain:
      if (view == View::QuickSpoken && spokenWord) speakQuickWord(*spokenWord);
      break;
    case Action::DismissCheckIn:
      if (view == View::QuickWords && checkinId.length() &&
          sendEvent("care_dismiss", "checkin_id", checkinId.c_str())) {
        openView(View::Home);
      }
      break;
    case Action::OpenFeedback:
      if (careMode && feedbackId.length()) openView(View::Feedback);
      break;
    case Action::FeedbackHelped:
    case Action::FeedbackMore:
      if (view == View::Feedback && feedbackId.length()) {
        JsonDocument message;
        message["event"] = "care_feedback";
        message["response_id"] = feedbackId;
        message["feedback"] = action == Action::FeedbackHelped ? "helped" : "more";
        if (sendJson(message)) openView(View::Home);
      }
      break;
    case Action::Mic: openView(View::MicOptions); break;
    case Action::RecordThem: beginRecording(false); break;
    case Action::RecordMe: beginRecording(true); break;
    case Action::StopCapture: stopRecording(); break;
    case Action::CancelClip: cancelCapture("Clip canceled."); break;
    case Action::UseClip: sendRecording(); break;
    case Action::ConfirmShare:
      if ((view == View::Draft || (view == View::QuickSpoken && spokenWord && draft == spokenWord->spoken)) &&
          draft.length() && draftId.length() && !draftLossy) openView(View::Confirm);
      break;
    case Action::Share:
      if (view == View::Confirm && draft.length() && draftId.length() && !draftLossy) sendEvent("share", "draft_id", draftId.c_str());
      openView(View::Home);
      break;
    case Action::Discard:
      if ((view == View::Draft || (!draft.length() && (view == View::Source || view == View::Explanation))) &&
          draftId.length()) sendEvent("discard", "draft_id", draftId.c_str());
      openView(View::Home);
      break;
    case Action::HearIncoming: requestPlayback("incoming", careMode); break;
    case Action::HearDraft: openView(View::ConfirmPlayback); break;
    case Action::PlayDraft:
      if (view == View::ConfirmPlayback && draftId.length()) requestPlayback("draft");
      break;
    default: break;
  }
}

void updateSuggestedWords(JsonArrayConst words) {
  if (words.size() != suggestedCount) return;
  uint8_t next[suggestedCount];
  uint16_t used = 0;
  for (uint8_t i = 0; i < suggestedCount; ++i) {
    const char* key = words[i] | "";
    uint8_t index = 0;
    while (index < wordCount && strcmp(key, quickPhrases[index].key)) ++index;
    if (index == wordCount || (used & (1 << index))) return;
    used |= 1 << index;
    next[i] = index;
  }
  memcpy(suggestedWords, next, sizeof(next));
}

void onLine() {
  JsonDocument message;
  if (deserializeJson(message, lineBuffer, lineLength)) return;
  const char* state = message["state"] | "";
  if (!strcmp(state, "probe")) {
    sendReady();
    lastHostMs = millis();
    return;
  }
  if (!strcmp(state, "keepalive")) {
    if (hostReady) lastHostMs = millis();
    return;
  }
  if (!strcmp(state, "screen_request") && hostReady && careMode) {
    const uint32_t requestedView = message["view"] | uint32_t(0);
    if (!requestedView) return;
    if (requestedView != screenView) screenPosition = screenPixelCount;
    screenView = requestedView;
    screenRequestedAfter = message["after"] | uint32_t(0);
    screenRequested = true;
    return;
  }
  if (!strcmp(state, "monitor_room") && hostReady && careMode) {
    const bool enabled = message["enabled"] | false;
    if (enabled != roomMonitoring) dirty = true;
    roomMonitoring = enabled;
    lastRoomCommand = millis();
    return;
  }
  if (!strcmp(state, "pulse_status") && hostReady && careMode) {
    const String source = message["source"] | "";
    const String status = message["status"] | "";
    const uint16_t bpm = message["bpm"] | uint16_t(0);
    const uint16_t baseline = message["baseline_bpm"] | uint16_t(0);
    if (view == View::Pulse && (source != pulseSource || status != pulseStatus || bpm != pulseBpm || baseline != pulseBaseline)) {
      dirty = true;
    }
    pulseSource = source;
    pulseStatus = status;
    pulseBpm = bpm;
    pulseBaseline = baseline;
    return;
  }
  if (!strcmp(state, "idle")) {
    disconnect();
    return;
  }
  if (!strcmp(state, "ready")) {
    lastHostMs = millis();
    if (!hostReady) dirty = true;
    hostReady = true;
    const bool nextCareMode = message["care_mode"] | false;
    if (nextCareMode != careMode) dirty = true;
    careMode = nextCareMode;
    if (!careMode) roomMonitoring = false;
    const uint32_t nextCaptureRevision = message["capture_revision"] | captureRevision;
    const bool taggedReply = message["capture_id"].is<uint32_t>();
    const uint32_t replyId = message["capture_id"] | uint32_t(0);
    const uint32_t draftCaptureId = message["draft_capture_id"] | uint32_t(0);
    const bool newCaptureReply = nextCaptureRevision != captureRevision;
    const bool completed = waitingForCapture && newCaptureReply && (!taggedReply || replyId == pendingCaptureId);
    const String reportedDraftId = message["draft_id"] | "";
    if (completed && (taggedReply ? draftCaptureId == pendingCaptureId : reportedDraftId != draftId)) {
      shownCaptureId = pendingCaptureId;
    }
    // Preserve the current display if a canceled clip reached the host just before Cancel.
    const bool staleDraft = draftCaptureId && draftCaptureId != shownCaptureId;
    const bool staleReply = taggedReply && newCaptureReply && replyId && !completed;
    const String nextDraft = staleDraft ? draft : String(message["draft"] | "");
    const String nextId = staleDraft ? draftId : reportedDraftId;
    const String nextIncoming = message["incoming"] | "";
    const String nextTranscript = staleDraft ? transcript : String(message["transcript"] | "");
    const String nextExplanation = staleDraft ? explanation : String(message["explanation"] | "");
    const String nextListenFeedback = staleDraft ? listenFeedback : String(message["listen_feedback"] | "");
    const String nextListenTone = staleDraft ? listenTone : String(message["listen_tone"] | "");
    const bool nextRecorded = staleDraft ? recorded : message["recorded"] | false;
    const bool nextListen = staleDraft ? listenReview : message["listen_review"] | false;
    const String nextStatus = staleReply || staleDraft ? hostStatus : String(message["status"] | "");
    const String nextCheckinId = message["checkin_id"] | "";
    const String nextFeedbackId = message["feedback_id"] | "";
    updateSuggestedWords(message["quick_words"].as<JsonArrayConst>());
    if (nextCheckinId != checkinId || nextFeedbackId != feedbackId) {
      if (view == View::Feedback && nextFeedbackId != feedbackId) {
        openView(View::Home);
      }
      dirty = true;
    }
    if (waitingForPhrase && nextId.length() && nextId != draftId) {
      waitingForPhrase = false;
      dirty = true;
    }
    if (completed) {
      waitingForCapture = false;
      listenResultReady = view == View::ListeningWork;
      if (!listenResultReady) pendingCaptureId = 0;
      localStatus = "";
      dirty = true;
    }
    captureRevision = nextCaptureRevision;
    const bool reviewChanged = nextId != draftId || nextDraft != draft || nextTranscript != transcript ||
                               nextExplanation != explanation || nextListenFeedback != listenFeedback ||
                               nextListenTone != listenTone || nextRecorded != recorded || nextListen != listenReview;
    if (reviewChanged &&
        (view == View::Draft || view == View::Confirm || view == View::ConfirmPlayback)) {
      startAction = Action::None;
      openView(View::Home, "The draft changed. Review again.");
    } else if (reviewChanged && (view == View::Source || view == View::Explanation || view == View::ListenReview)) {
      startAction = Action::None;
      openView(View::Home, "The review changed. Open it again.");
    } else if (nextIncoming != incoming && view == View::Incoming) {
      startAction = Action::None;
      openView(View::Incoming);
    } else if (nextStatus != hostStatus || nextIncoming != incoming || reviewChanged) {
      localStatus = "";
      dirty = true;
    }
    draft = nextDraft;
    draftId = nextId;
    incoming = nextIncoming;
    transcript = nextTranscript;
    explanation = nextExplanation;
    listenFeedback = nextListenFeedback;
    listenTone = nextListenTone;
    recorded = nextRecorded;
    listenReview = nextListen;
    hostStatus = nextStatus;
    checkinId = nextCheckinId;
    feedbackId = nextFeedbackId;
    draftLossy = false;
    screenText(draft, &draftLossy);
  } else if (message["audio"].is<const char*>() && hostReady) {
    lastHostMs = millis();
    onAudio(message);
  }
}

void readHost() {
  // Limit work each loop so incoming audio cannot starve the touch screen.
  for (int i = 0; i < 4096 && Serial.available(); ++i) {
    const char c = Serial.read();
    if (c == '\n') {
      if (!skipLine && lineLength) {
        lineBuffer[lineLength] = '\0';
        onLine();
      }
      skipLine = false;
      lineLength = 0;
    } else if (!skipLine && c != '\r') {
      if (lineLength + 1 == sizeof(lineBuffer)) skipLine = true;
      else lineBuffer[lineLength++] = c;
    }
  }
}

void updateTouch() {
  bool pressed;
  uint16_t x, y;
  if (!touchUpdate(pressed, x, y)) return;
  if (pressed && !wasTouched) {
    startAction = actionAt(x, y);
    dragFromReading = isReading() && y >= readingTop() && y < readingBottom();
    dragStartY = y;
    dragStartOffset = readingOffset;
  } else if (pressed && dragFromReading) {
    const int height = readingBottom() - readingTop();
    const int next = clampReadingScroll(dragStartOffset + dragStartY - y, readingHeight, height);
    if (next != readingOffset) {
      const int end = clampReadingScroll(readingHeight, readingHeight, height);
      if (view == View::Draft && (readingOffset == end || next == end)) dirty = true;
      readingOffset = next;
      readingDirty = true;
    }
  } else if (pressed && startAction != actionAt(x, y)) {
    startAction = Action::None;
  } else if (!pressed && wasTouched) {
    const auto selected = startAction;
    startAction = Action::None;
    dragFromReading = false;
    activate(selected);
  }
  wasTouched = pressed;
}

void setup() {
  if (wordPreferences.begin("empath_words")) fixedWords = wordPreferences.getBool("fixed", true);
  Serial.setRxBufferSize(8192);
  Serial.setTxBufferSize(4096);
  Serial.setTxTimeoutMs(10);
  Serial.begin(115200);
  Wire.setBufferSize(128);
  Wire.begin(8, 18, 400000);
  startDisplay();
  startTouch();
  startAudio();
  startMotion();
  roomClimate.begin();
  analogReadResolution(12);
  analogSetPinAttenuation(pulsePin, ADC_11db);
  analogSetPinAttenuation(externalSoundPin, ADC_11db);
  pinMode(externalThresholdPin, INPUT_PULLDOWN);
  micPcm = static_cast<int16_t*>(ps_malloc(maxMicSamples * 2));
  speakerPcm = static_cast<int16_t*>(ps_malloc(maxSpeakerSamples * 2));
  drawScreen();
  if (Serial) sendReady();
}

void reportPulse() {
  constexpr uint8_t batchSize = 12;
  constexpr uint32_t interval = 10;
  static uint16_t samples[batchSize];
  static uint32_t times[batchSize];
  static uint8_t count = 0;
  static uint32_t lastSample = 0;

  if (!hostReady || !careMode || view == View::Recording || sending || expectAudio || receiving || playing) {
    count = 0;
    return;
  }
  const uint32_t now = millis();
  if (now - lastSample < interval) return;
  if (now - lastSample > 100) count = 0;
  lastSample = now;
  samples[count] = analogRead(pulsePin);
  times[count] = now;
  if (++count < batchSize) return;

  JsonDocument message;
  message["event"] = "pulse";
  message["last_ms"] = now;
  auto batch = message["samples"].to<JsonArray>();
  for (uint8_t i = 0; i < batchSize; ++i) {
    auto point = batch.add<JsonArray>();
    point.add(now - times[i]);
    point.add(samples[i]);
  }
  sendJson(message);
  count = 0;
}

void reportMotion() {
  static uint32_t lastSample = 0;
  static uint8_t count = 0;
  static int16_t previous[3];
  static uint32_t movement = 0;
  if (!hostReady || !careMode || !motionAddress || playing || expectAudio || receiving || sending ||
      waitingForCapture || view == View::Recording) {
    count = 0;
    movement = 0;
    return;
  }
  if (millis() - lastSample < 20) return;
  lastSample = millis();
  int16_t axes[3];
  if (!motionSample(axes)) {
    count = 0;
    movement = 0;
    return;
  }
  for (uint8_t axis = 0; axis < 3; ++axis) {
    if (count) movement += abs(int32_t(axes[axis]) - previous[axis]);
    previous[axis] = axes[axis];
  }
  if (++count < 50) return;
  JsonDocument message;
  message["event"] = "motion";
  message["activity_mg"] = uint64_t(movement) * 1000 / (16384 * 49);
  sendJson(message);
  count = 0;
  movement = 0;
}

void reportRoomLevel() {
  static uint32_t lastStatus = 0;
  static bool collecting = false;
  static size_t settleFrames = 0;
  static size_t count = 0;
  static int64_t sum = 0;
  static uint64_t squares = 0;
  const uint32_t now = millis();
  if (roomMonitoring && now - lastRoomCommand >= 4000) {
    roomMonitoring = false;
    dirty = true;
  }
  const bool paused = view == View::Recording || view == View::Clip || sending || waitingForCapture ||
                      expectAudio || receiving || playing;
  const char* status = nullptr;
  if (roomMonitoring) {
    if (micIsMuted()) status = "muted";
    else if (paused) status = "paused";
    else {
      if (!microphoneReady) initializeMicrophone();
      if (!microphoneReady) status = "unavailable";
    }
  }
  if (!roomMonitoring || status) {
    collecting = false;
    count = 0;
    sum = 0;
    squares = 0;
    if (status && now - lastStatus >= 350) {
      sendEvent("room", "status", status);
      lastStatus = now;
    }
    return;
  }
  if (!collecting) {
    collecting = true;
    settleFrames = sampleRate / 4;
  }
  size_t bytes = 0;
  i2s_channel_read(audioBus.rxChan(), stereo, sizeof(stereo), &bytes, 6);
  for (size_t frame = 0; frame < bytes / (2 * sizeof(int16_t)); ++frame) {
    if (settleFrames) {
      --settleFrames;
      continue;
    }
    const int32_t sample = stereo[2 * frame + 1];
    sum += sample;
    squares += sample * sample;
    ++count;
  }
  if (count < sampleRate / 2) return;
  const double mean = double(sum) / count;
  const double power = max(0.0, double(squares) / count - mean * mean);
  if (power <= 0) {
    sendEvent("room", "status", "unavailable");
  } else {
    const long dbfs = lround(100.0 * log10(power / (32768.0 * 32768.0)));
    JsonDocument message;
    message["event"] = "room";
    message["dbfs_x10"] = constrain(dbfs, -900L, 0L);
    sendJson(message);
  }
  count = 0;
  sum = 0;
  squares = 0;
}

void reportEnvironment() {
  static uint32_t lastClimate = 0;
  static uint32_t lastSample = 0;
  static uint32_t lastReport = 0;
  static float temperature = NAN;
  static float humidity = NAN;
  static uint16_t soundPeak = 0;
  static uint16_t soundBias = 0;
  static uint16_t thresholdEdges = 0;
  static bool lastThreshold = false;
  static uint8_t soundBursts = 0;
  const uint32_t now = millis();
  const bool busy = view == View::Recording || view == View::Clip || sending || waitingForCapture ||
                    expectAudio || receiving || playing;
  if (!hostReady || !careMode || busy) {
    soundPeak = 0;
    soundBursts = 0;
    thresholdEdges = 0;
    return;
  }
  if (now - lastClimate >= 2500) {
    lastClimate = now;
    humidity = roomClimate.readHumidity();
    temperature = roomClimate.readTemperature();
  }
  if (!roomMonitoring || micIsMuted()) {
    soundPeak = 0;
    soundBursts = 0;
    thresholdEdges = 0;
  } else if (now - lastSample >= 70) {
    lastSample = now;
    constexpr uint16_t samples = 64;
    uint32_t total = 0;
    uint32_t squares = 0;
    for (uint16_t i = 0; i < samples; ++i) {
      const uint32_t sample = analogRead(externalSoundPin);
      const bool threshold = digitalRead(externalThresholdPin);
      if ((soundBursts || i) && threshold != lastThreshold) ++thresholdEdges;
      lastThreshold = threshold;
      total += sample;
      squares += sample * sample;
      delayMicroseconds(80);
    }
    const double mean = double(total) / samples;
    const double power = max(0.0, double(squares) / samples - mean * mean);
    soundPeak = max(soundPeak, uint16_t(lround(sqrt(power))));
    soundBias = uint16_t(lround(mean));
    ++soundBursts;
  }
  if (now - lastReport < 700) return;
  lastReport = now;
  JsonDocument message;
  message["event"] = "environment";
  if (isfinite(temperature) && isfinite(humidity)) {
    message["temp_c_x10"] = lround(temperature * 10);
    message["humidity_pct_x10"] = lround(humidity * 10);
  }
  if (soundBursts) {
    message["sound_adc"] = soundPeak;
    message["sound_bias_adc"] = soundBias;
    message["sound_threshold_edges"] = thresholdEdges;
  }
  sendJson(message);
  soundPeak = 0;
  soundBursts = 0;
  thresholdEdges = 0;
}

void loop() {
  if (hostReady && millis() - lastHostMs > hostTimeoutMs) disconnect();
  if (micIsMuted()) microphoneReady = false;
  if (expectAudio && millis() - lastAudioMs > 12000) {
    stopPlayback();
    localStatus = "No audio yet. Tap to try again.";
  }
  readHost();
  if ((sending || waitingForCapture) && millis() - captureRequestMs > captureReplyTimeoutMs) {
    cancelCapture("No mic result yet. Try again.");
  }
  if (waitingForPhrase && millis() - phraseRequestMs > phraseReplyTimeoutMs) {
    waitingForPhrase = false;
    openView(View::Home, "No draft yet. Try Quick words again.");
  }
  if (attentionHighlight && millis() - attentionStarted >= 600) {
    attentionHighlight = false;
    if (view == View::QuickWords) dirty = true;
  }
  if (dirty) drawScreen();
  else if (readingDirty && isReading()) {
    drawReadingContent();
    flushDisplayRows(readingTop(), readingBottom() - readingTop());
    readingDirty = false;
  }
  updateTouch();
  if (listenResultReady && !wasTouched) {
    View next = View::Home;
    if (recorded && draftId.length() && shownCaptureId == pendingCaptureId) {
      next = listenReview ? View::ListenReview : draft.length() ? View::Draft : View::Source;
    }
    pendingCaptureId = 0;
    listenResultReady = false;
    openView(next);
  }
  if (hostReady && careMode && view == View::Home && !wasTouched && !playing && !expectAudio &&
      !receiving && !sending && !waitingForCapture && !waitingForPhrase && (!draftId.length() || listenReview) &&
      checkinId.length() && checkinId != shownCheckin) {
    openQuickWords(true);
  }
  if (view == View::Recording) advanceCapture();
  if (sending) advanceUpload();
  if (playing) advancePlayback();
  reportPulse();
  reportMotion();
  reportRoomLevel();
  reportEnvironment();
  sendScreenChunk();
  delay(3);
}
