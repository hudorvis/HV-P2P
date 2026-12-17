#!/usr/bin/env python3
"""Exercise actual PDM RAM history after wrap, without an SD device or ESP32."""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

pdm = next(Path(__file__).resolve().parents[1].glob("HV_P2P_PDM_v*"))
header = (pdm / "pdm_log.h").read_text(encoding="utf-8")
source = (pdm / "pdm_log.cpp").read_text(encoding="utf-8")
harness = """
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
using std::max;
#define portENTER_CRITICAL(lock) ((void)0)
#define portEXIT_CRITICAL(lock) ((void)0)
void xTaskNotifyGive(int) {}
constexpr int logTaskHandle = 0;
uint64_t uptimeMs() { return 20; }
"""
harness += header[
    header.index("struct Sample {") : header.index("struct HistoryPage {")
]
harness += re.search(r"constexpr unsigned RING_SIZE = \d+;", source).group() + "\n"
harness += source[
    source.index("Sample ring[RING_SIZE]") : source.index("bool exclusive =")
]
harness += source[
    source.index("uint64_t oldestSequence()") : source.index("bool decimal(")
]
harness += source[
    source.index("void publishSample(") : source.index("SdReadLease::SdReadLease()")
]
harness += r"""
int main() {
  Sample recent[RECENT_PAGE]{};
  assert(!liveSnapshot(0, recent).hasSample);
  timeBase = 50000;
  for (unsigned n = 1; n <= RING_SIZE + 17; ++n) {
    Sample s{};
    s.t = n * 100;
    s.v[2] = n;
    publishSample(s);
    if (n == 5 || n == RING_SIZE) {
      auto first = liveSnapshot(0, recent);
      assert(!first.gap && first.count == std::min(n, RECENT_PAGE));
      assert(first.more == (n > RECENT_PAGE));
    }
  }
  uint64_t cursor = 0;
  unsigned count = 0, pages = 0;
  while (true) {
    auto page = liveSnapshot(cursor, recent);
    if (!pages) std::printf("Wrapped RAM, gap=%d first page=%u\n", int(page.gap), page.count);
    std::fflush(stdout);
    assert(page.gap == (pages == 0));
    assert(page.count > 0 && page.count <= RECENT_PAGE);
    assert(page.latest.t == timeBase + 100 * published);
    assert(!page.sdMounted && page.storedThrough == 0);
    for (unsigned i = 0; i < page.count; ++i) {
      const unsigned sample = 18 + count++;
      assert(recent[i].t == timeBase + 100 * sample);
      assert(recent[i].v[2] == sample);
      cursor = recent[i].t;
    }
    ++pages;
    if (!page.more) break;
    assert(pages <= RING_SIZE / RECENT_PAGE);
  }
  assert(count == RING_SIZE);
  assert(liveSnapshot(cursor, recent).count == 0);
  assert(liveSnapshot(cursor + 1, recent).count == 0);
  assert(liveSnapshot(0, nullptr).count == 0);
  std::printf("PDM_RING_PASS %u retained samples in %u pages\n", count, pages);
}
"""
with TemporaryDirectory() as tmp:
    source_file = Path(tmp) / "ram.cpp"
    program = Path(tmp) / "ring"
    source_file.write_text(harness, encoding="utf-8")
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            str(source_file),
            "-o",
            str(program),
        ],
        check=True,
    )
    subprocess.run([str(program)], check=True, cwd=tmp, timeout=10)
