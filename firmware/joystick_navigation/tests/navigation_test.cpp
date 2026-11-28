#include "../navigation.h"

#include <cassert>
#include <vector>

int main() {
  using Key = NavigationKey;
  JoystickNavigation joystick;
  std::vector<Key> keys;
  uint32_t clock = 0;
  const auto hold = [&](int x, int y, bool pressed, int duration, bool mounted = true) {
    for (int elapsed = 0; elapsed < duration; elapsed += 8) {
      const Key key = joystick.update(x, y, pressed, mounted, clock);
      if (key != Key::none) keys.push_back(key);
      clock += 8;
    }
  };

  hold(1600, 600, false, 1000);  // Held when USB was attached.
  hold(1650, 1640, true, 1000);  // Held button cannot arm it either.
  hold(1640, 1650, false, 1000); // Rest or an unplugged module held by the dividers.
  assert(keys.empty());

  hold(800, 620, false, 100);    // Ignore diagonals.
  hold(1645, 770, false, 1000);  // Held direction sends one tap.
  hold(1660, 2500, false, 500);  // Can't rearm by crossing directly to another direction.
  assert((keys == std::vector{Key::previous}));

  hold(1650, 1660, false, 80);
  hold(1670, 2600, false, 80);
  hold(1630, 1640, false, 80);
  hold(800, 1640, false, 80);
  hold(1650, 1610, false, 80);
  hold(2800, 1650, false, 80);
  assert((keys == std::vector{Key::previous, Key::next, Key::left, Key::right}));

  hold(1630, 1630, false, 80);
  hold(1630, 1630, true, 20);   // A short mechanical bounce.
  hold(1630, 1630, false, 15);
  hold(1630, 1630, true, 1000);
  assert(keys.size() == 5 && keys.back() == Key::select);

  hold(1640, 1640, true, 300, false);
  hold(1640, 1640, true, 500);  // Reconnect while the button is held.
  hold(1650, 1650, false, 1200);
  assert(keys.size() == 5);
}
