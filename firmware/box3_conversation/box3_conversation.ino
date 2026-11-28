#include <ArduinoJson.h>
#include <mbedtls/base64.h>

#include "BoxHardware.h"
#include "BoxScreen.h"

constexpr size_t maxMicSamples = 8 * sampleRate;
constexpr size_t maxSpeakerSamples = 10 * sampleRate;
constexpr size_t framesPerTransfer = 192;
constexpr size_t serialLineLimit = 6144;
constexpr uint32_t hostTimeoutMs = 8000;
constexpr uint32_t captureReplyTimeoutMs = 12000;
constexpr uint32_t phraseReplyTimeoutMs = 6000;

struct QuickPhrase {
  const char* label;
  const char* key;
  Action action;
};

constexpr QuickPhrase quickPhrases[] = {
  {"Too loud", "too_loud", Action::TooLoud},
  {"More time", "more_time", Action::MoreTime},
  {"Break", "break", Action::Break},
  {"Water", "water", Action::Water},
  {"Help", "help", Action::Help},
  {"I'm okay", "okay", Action::Okay},
};

String incoming;
String draft;
String draftId;
String transcript;
String explanation;
bool recorded = false;
String hostStatus;
String localStatus;
View view = View::Home;
uint16_t page = 0;
bool draftLossy = false;
bool dirty = true;
bool hostReady = false;
uint32_t lastHostMs = 0;
bool waitingForPhrase = false;
uint32_t phraseRequestMs = 0;
Action startAction = Action::None;
bool wasTouched = false;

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
  page = 0;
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
  sendJson(message);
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

void disconnect() {
  hostReady = false;
  incoming = "";
  draft = "";
  draftId = "";
  transcript = "";
  explanation = "";
  recorded = false;
  hostStatus = "";
  clearMic();
  waitingForCapture = false;
  waitingForPhrase = false;
  captureRevision = 0;
  stopPlayback();
  nextAudioSequence = 0;
  lastAudioRecord = AudioRecord::None;
  openView(View::Home);
}

void drawReading() {
  const bool reviewing = view == View::Draft;
  const bool source = view == View::Source;
  const bool note = view == View::Explanation;
  const String& value = reviewing ? draft : source ? transcript : note ? explanation : incoming;
  bool lossy = false;
  const String sample = screenText(value, &lossy);
  const auto end = drawWrapped(sample, pageStart(sample, page), linesPerPage, true, 55);
  const bool more = end < sample.length();
  const Action reviewBack = draft.length() ? Action::Draft : Action::Home;
  const Action firstBack = source ? reviewBack : note && transcript.length() ? Action::Source : Action::Home;

  textAt(reviewing ? "Review private draft" : note ? "Explanation" :
         source && recorded ? "Recorded words" : "Original words", 12, 12, 2);
  const String pageLabel = "Page " + String(page + 1);
  textAt(lossy ? "Read exact text on the Mac." : source && recorded ? "Check transcript. " + pageLabel : pageLabel,
         12, 35, 1, muted);
  drawButton(page ? "Previous" : "Back", 12, 137, 144, 44, page ? Action::Previous : firstBack);
  if (more) {
    drawButton("Next", 164, 137, 144, 44, Action::Next, true);
  } else if (reviewing) {
    drawButton("Review & send", 164, 137, 144, 44,
               draft.length() && draftId.length() && !draftLossy ? Action::ConfirmShare : Action::None, true);
  } else if (view == View::Incoming) {
    drawButton("Hear aloud", 164, 137, 144, 44,
               speakerReady && speakerPcm && incoming.length() && !expectAudio ? Action::HearIncoming : Action::None, true);
  }

  if (reviewing && transcript.length()) {
    drawButton("Original", 12, 187, 144, 44, Action::Source);
    drawButton("Discard draft", 164, 187, 144, 44, Action::Discard);
  } else if (reviewing) {
    drawButton("Discard draft", 12, 187, 296, 44, Action::Discard);
  } else if (source && explanation.length()) {
    const bool canDismiss = !draft.length() && draftId.length();
    drawButton("Explanation", 12, 187, canDismiss ? 144 : 296, 44, Action::Explain);
    if (canDismiss) drawButton("Dismiss", 164, 187, 144, 44, Action::Discard);
  } else if ((source || note) && !draft.length() && draftId.length()) {
    drawButton("Dismiss", 12, 187, 296, 44, Action::Discard);
  } else {
    drawButton("Back to EMpath", 12, 187, 296, 44, Action::Home);
  }
}

void drawScreen() {
  if (!canvas) return;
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
  } else if (view == View::Home) {
    textAt("EMpath", 12, 6, 2);
    const String homeStatus = waitingForCapture ? "Transcribing on the Mac..."
      : sending ? "Sending clip to the Mac..."
      : waitingForPhrase ? "Preparing your private draft..." : status;
    textAt(hostReady ? screenText(homeStatus).substring(0, 46) : "Connect EMpath on the Mac.", 12, 26, 1, muted);
    canvas->fillRoundRect(12, 39, 296, 53, 6, faded);
    const bool hasDraft = draft.length();
    const bool hasPrivateReview = transcript.length() || explanation.length();
    const bool preparingDraft = waitingForCapture || sending || waitingForPhrase;
    textAt(hasDraft ? "PRIVATE DRAFT PREVIEW" : hasPrivateReview ? "PRIVATE REVIEW" : "LATEST WORDS", 22, 44, 1, muted);
    const String& summary = hasDraft ? draft : explanation.length() ? explanation :
                            hasPrivateReview ? transcript : incoming;
    if (summary.length()) drawWrapped(screenText(summary), 0, 2, true, 55, 22, 22, 17);
    else textAt("Ready when you are", 22, 55, 2);
    const Action previewAction = hasDraft ? Action::Draft : transcript.length() ? Action::Source :
                                 explanation.length() ? Action::Explain : Action::Incoming;
    drawButton(hasDraft ? "Review draft" : hasPrivateReview ? "Review words" : "Read words", 12, 95, 144, 44,
               hostReady && !preparingDraft && summary.length() ? previewAction : Action::None, hasDraft || hasPrivateReview);
    drawButton("Clarify", 164, 95, 144, 44,
               hostReady && incoming.length() && !preparingDraft ? Action::Clarify : Action::None);
    drawButton("Quick words", 12, 143, 296, 44,
               hostReady && !preparingDraft && !expectAudio ? Action::QuickWords : Action::None, !hasDraft);
    drawButton("Use mic", 12, 191, 144, 44,
               hostReady && micAvailable() && !preparingDraft ? Action::Mic : Action::None);
    drawButton("Hear aloud", 164, 191, 144, 44,
               hostReady && speakerReady && speakerPcm && (hasDraft || (!hasPrivateReview && incoming.length())) &&
                   !expectAudio && !preparingDraft
               ? (hasDraft ? Action::HearDraft : Action::HearIncoming) : Action::None);
    if (touchAddress == 0) textAt("Touch controller unavailable.", 12, 26, 1, warning);
  } else if (view == View::Incoming || view == View::Draft || view == View::Source || view == View::Explanation) {
    drawReading();
  } else if (view == View::Confirm) {
    textAt("Share this draft?", 12, 12, 2);
    textAt("Your partner will see", 12, 65, 2);
    textAt("the words you reviewed.", 12, 89, 2);
    drawButton("Back", 12, 174, 144, 54, Action::Draft);
    drawButton("Share", 164, 174, 144, 54, Action::Share, true);
  } else if (view == View::ConfirmPlayback) {
    textAt("Play draft aloud?", 12, 12, 2);
    textAt("This will use the", 12, 65, 2);
    textAt("BOX speaker.", 12, 89, 2);
    drawButton("Back", 12, 174, 144, 54, Action::Home);
    drawButton("Play", 164, 174, 144, 54, Action::PlayDraft, true);
  } else if (view == View::QuickWords) {
    textAt("Quick words", 12, 12, 2);
    textAt("Choose what to draft.", 12, 36, 1, muted);
    drawButton("Back", 216, 7, 92, 43, Action::Home);
    for (size_t i = 0; i < sizeof(quickPhrases) / sizeof(quickPhrases[0]); ++i) {
      const auto& phrase = quickPhrases[i];
      drawButton(phrase.label, 12 + (i % 2) * 152, 57 + (i / 2) * 58, 144, 52, phrase.action);
    }
  } else if (view == View::MicOptions) {
    textAt("Use the mic", 12, 12, 2);
    textAt(status.length() ? screenText(status).substring(0, 46) : "Whose words are you recording?", 12, 43, 1, muted);
    drawButton("My words", 12, 78, 296, 57, Action::RecordMe, true);
    drawButton("Their words", 12, 143, 296, 56, Action::RecordThem);
    drawButton("Back", 12, 205, 296, 28, Action::Home);
  } else if (view == View::Recording) {
    textAt("Recording", 12, 12, 2, warning);
    textAt(composeClip ? "Help me say it" : "Make it clearer", 12, 56, 2);
    textAt(String(micSamples / sampleRate) + " / 8 seconds", 12, 88, 2);
    drawButton("Cancel", 12, 174, 144, 54, Action::CancelClip);
    drawButton("Stop", 164, 174, 144, 54, Action::StopCapture, true);
  } else if (view == View::Clip) {
    textAt("Use recording?", 12, 12, 2);
    textAt("The clip goes to the Mac", 12, 65, 2);
    textAt("for a private preview.", 12, 89, 2);
    drawButton("Discard", 12, 174, 144, 54, Action::CancelClip);
    drawButton("Use clip", 164, 174, 144, 54, Action::UseClip, true);
  }

  flushDisplayRows(0, screenHeight);
  dirty = false;
}

void beginRecording(bool compose) {
  if (!micAvailable() || expectAudio || sending || waitingForCapture) return;
  if (micIsMuted()) {
    openView(View::MicOptions, "Unmute the BOX-3 to record.");
    return;
  }
  if (!microphoneReady) initializeMicrophone();
  if (!microphoneReady) {
    openView(View::MicOptions, "Microphone unavailable.");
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

void stopRecording() {
  recordWallMs = millis() - recordStart;
  openView(View::Clip);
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
  if (micSamples < sampleRate / 4) {
    clearMic();
    openView(View::Home, "Try a slightly longer clip.");
    return;
  }
  JsonDocument message;
  message["event"] = "audio_begin";
  message["mode"] = composeClip ? "compose" : "clarify";
  message["rate"] = sampleRate;
  if (!sendJson(message)) {
    clearMic();
    openView(View::Home, "USB sending failed. Try again.");
    return;
  }
  sending = true;
  captureRequestMs = millis();
  openView(View::Home);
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
    waitingForCapture = sendJson(done);
    clearMic();
    captureRequestMs = millis();
    if (!waitingForCapture) localStatus = "USB sending failed. Try again.";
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

void requestPlayback(const char* target) {
  if (expectAudio || playing) return;
  const String& words = !strcmp(target, "draft") ? draft : incoming;
  if (!words.length()) return;
  if (sendEvent("hear", "target", target)) {
    playbackText = words;
    nextAudioSequence = 0;
    lastAudioRecord = AudioRecord::None;
    expectAudio = true;
    lastAudioMs = millis();
    openView(View::Home, "Preparing audio...");
  }
}

void activate(Action action) {
  if (action == Action::None) return;
  if (action == Action::StopSound) {
    stopPlayback();
    return;
  }
  if (!hostReady) return;
  if (view == View::QuickWords) {
    for (const auto& phrase : quickPhrases) {
      if (action != phrase.action) continue;
      waitingForPhrase = sendEvent("phrase", "key", phrase.key);
      phraseRequestMs = millis();
      openView(View::Home, waitingForPhrase ? "" : "USB sending failed. Try again.");
      return;
    }
  }
  switch (action) {
    case Action::Home: openView(View::Home); break;
    case Action::Incoming: openView(View::Incoming); break;
    case Action::Draft: openView(View::Draft); break;
    case Action::Source: openView(View::Source); break;
    case Action::Explain: openView(View::Explanation); break;
    case Action::Previous: if (page) --page; dirty = true; break;
    case Action::Next: ++page; dirty = true; break;
    case Action::Clarify: sendEvent("clarify"); openView(View::Home, "Checking the words..."); break;
    case Action::QuickWords: openView(View::QuickWords); break;
    case Action::Mic: openView(View::MicOptions); break;
    case Action::RecordThem: beginRecording(false); break;
    case Action::RecordMe: beginRecording(true); break;
    case Action::StopCapture: stopRecording(); break;
    case Action::CancelClip: clearMic(); openView(View::Home); break;
    case Action::UseClip: sendRecording(); break;
    case Action::ConfirmShare:
      if (view == View::Draft && draft.length() && draftId.length() && !draftLossy) openView(View::Confirm);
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
    case Action::HearIncoming: requestPlayback("incoming"); break;
    case Action::HearDraft: openView(View::ConfirmPlayback); break;
    case Action::PlayDraft:
      if (view == View::ConfirmPlayback && draftId.length()) requestPlayback("draft");
      break;
    default: break;
  }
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
  if (!strcmp(state, "idle")) {
    disconnect();
    return;
  }
  if (!strcmp(state, "ready")) {
    lastHostMs = millis();
    if (!hostReady) dirty = true;
    hostReady = true;
    const String nextDraft = message["draft"] | "";
    const String nextId = message["draft_id"] | "";
    const String nextIncoming = message["incoming"] | "";
    const String nextTranscript = message["transcript"] | "";
    const String nextExplanation = message["explanation"] | "";
    const bool nextRecorded = message["recorded"] | false;
    const String nextStatus = message["status"] | "";
    if (waitingForPhrase && nextId.length() && nextId != draftId) {
      waitingForPhrase = false;
      dirty = true;
    }
    const uint32_t nextCaptureRevision = message["capture_revision"] | captureRevision;
    if (waitingForCapture && nextCaptureRevision != captureRevision) {
      waitingForCapture = false;
      localStatus = "";
      dirty = true;
    }
    captureRevision = nextCaptureRevision;
    const bool reviewChanged = nextId != draftId || nextDraft != draft || nextTranscript != transcript ||
                               nextExplanation != explanation || nextRecorded != recorded;
    if (reviewChanged &&
        (view == View::Draft || view == View::Confirm || view == View::ConfirmPlayback)) {
      startAction = Action::None;
      openView(View::Home, "The draft changed. Review again.");
    } else if (reviewChanged && (view == View::Source || view == View::Explanation)) {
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
    recorded = nextRecorded;
    hostStatus = nextStatus;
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
  } else if (pressed && startAction != actionAt(x, y)) {
    startAction = Action::None;
  } else if (!pressed && wasTouched) {
    const auto selected = startAction;
    startAction = Action::None;
    activate(selected);
  }
  wasTouched = pressed;
}

void setup() {
  Serial.setRxBufferSize(8192);
  Serial.setTxBufferSize(4096);
  Serial.setTxTimeoutMs(10);
  Serial.begin(115200);
  Wire.setBufferSize(128);
  Wire.begin(8, 18, 400000);
  startDisplay();
  startTouch();
  startAudio();
  micPcm = static_cast<int16_t*>(ps_malloc(maxMicSamples * 2));
  speakerPcm = static_cast<int16_t*>(ps_malloc(maxSpeakerSamples * 2));
  drawScreen();
  if (Serial) sendReady();
}

void loop() {
  if (hostReady && millis() - lastHostMs > hostTimeoutMs) disconnect();
  if (micIsMuted()) microphoneReady = false;
  if (expectAudio && millis() - lastAudioMs > 12000) {
    stopPlayback();
    openView(View::Home, "No audio yet. Try Hear aloud again.");
  }
  readHost();
  if ((sending || waitingForCapture) && millis() - captureRequestMs > captureReplyTimeoutMs) {
    clearMic();
    waitingForCapture = false;
    openView(View::Home, "No mic result yet. Try again.");
  }
  if (waitingForPhrase && millis() - phraseRequestMs > phraseReplyTimeoutMs) {
    waitingForPhrase = false;
    openView(View::Home, "No draft yet. Try Quick words again.");
  }
  if (dirty) drawScreen();
  updateTouch();
  if (view == View::Recording) advanceCapture();
  if (sending) advanceUpload();
  if (playing) advancePlayback();
  delay(3);
}
