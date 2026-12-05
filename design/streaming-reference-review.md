# Streaming reference review

References: Netflix official mobile redesign (2026), https://about.netflix.com/en/news/introducing-exciting-new-ways-to-find-and-enjoy-your-next-favorite-on-mobile ; IVI Android navigation, https://ask.ivi.ru/knowledge-bases/10/articles/30517-navigatsiya-v-prilozhenii-ivi-dlya-android .

Concrete differences from the previous native implementation: search should use a three-column artwork grid, not horizontal rails for every result; avoid repeated poster titles and metadata when the artwork itself carries a title, retain accessible labels and missing-art title fallback; reserve actual layout space for navigation, not overlay hit regions. Keep original Lampa plugin actions, TV sidebar per user preference, and warm Lampa palette. No third-party assets copied. Physical-device visual acceptance remains required.
