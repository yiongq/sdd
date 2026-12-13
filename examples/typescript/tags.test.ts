import assert from "node:assert/strict";
import test from "node:test";
import { splitTags } from "./tags.ts";

test("1. Trim tags", () => {
  assert.deepEqual(splitTags(" red ,\t蓝\t"), ["red", "蓝"]);
});

test("2. Skip empty fields", () => {
  assert.deepEqual(splitTags(",red, ,\t,"), ["red"]);
  assert.deepEqual(splitTags(""), []);
});

test("3. Keep first occurrence and case", () => {
  assert.deepEqual(splitTags("red,Blue, red ,blue"), ["red", "Blue", "blue"]);
});
