export function splitTags(text: string): string[] {
  const tags = new Set<string>();
  for (const part of text.split(",")) {
    const tag = part.replace(/^[ \t]+|[ \t]+$/g, "");
    if (tag) tags.add(tag);
  }
  return [...tags];
}
