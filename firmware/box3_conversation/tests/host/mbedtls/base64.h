#pragma once

#include <cstddef>

// Encode synthetic microphone data so the fixture can run the full upload path.
inline int mbedtls_base64_encode(unsigned char* destination, size_t capacity, size_t* written,
                                 const unsigned char* source, size_t size) {
  constexpr char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  *written = 4 * ((size + 2) / 3);
  if (capacity <= *written) return 1;
  for (size_t i = 0, out = 0; i < size; i += 3) {
    const unsigned a = source[i];
    const unsigned b = i + 1 < size ? source[i + 1] : 0;
    const unsigned c = i + 2 < size ? source[i + 2] : 0;
    destination[out++] = alphabet[a >> 2];
    destination[out++] = alphabet[((a & 3) << 4) | (b >> 4)];
    destination[out++] = i + 1 < size ? alphabet[((b & 15) << 2) | (c >> 6)] : '=';
    destination[out++] = i + 2 < size ? alphabet[c & 63] : '=';
  }
  destination[*written] = 0;
  return 0;
}

// Playback only checks the outgoing speaker request in this UI fixture.
inline int mbedtls_base64_decode(unsigned char*, size_t, size_t*, const unsigned char*, size_t) { return 1; }
