# Source corrections

Every change made to `source.txt` after the Gutenberg import, apart from `─` → `—`. Chapter 1's 11 corrections are in commit `7a99b8cb`, chapter 2's in `e00fac52` and `14a9a4d5`.

Since 2027-01-01 clear misprints are corrected without asking first and logged here. Variant characters and readings on which editions honestly differ are left alone.

| Date | Place | Was | Now | Evidence |
|---|---|---|---|---|
| 2026-12-31 | ch3 p8 | 不諭大小 | 不論大小 | compared editions; approved by the editor |
| 2026-12-31 | ch3 p10 | 何南中部掾吏 | 河南中部掾吏 | same |
| 2026-12-31 | ch3 p17 | 誅官聽罷 | 諸官聽罷 | same |
| 2026-12-31 | ch3 p18 | 丁原義兄 | 丁原義兒 | same |
| 2026-12-31 | ch3 p27 | 太傳袁隗 | 太傅袁隗 | same |
| 2026-12-31 | ch3 p21 | 虎賁中郎李肅 | 虎賁中郎將李肅 | same |
| 2026-12-31 | ch3 p27 | 立陳留王皇帝 | 立陳留王為帝 | same |
| 2027-01-01 | ch3 p18 | 器字軒昂 | 器宇軒昂 | both simplified editions; the book's own 器宇軒昂 in two later places; only this form is in moedict; approved by the editor |
| 2027-01-02 | ch4 p2 | 奔翼州去了 | 奔冀州去了 | Wikisource and both simplified editions |
| 2027-01-02 | ch4 p2 | 太傳袁隗 | 太傅袁隗 | Wikisource and both simplified editions |
| 2027-01-02 | ch4 p2 | 收豪傑以聚徙眾 | 收豪傑以聚徒眾 | Wikisource and both simplified editions |
| 2027-01-02 | ch4 p3 | 皇帝，海內仰望 | 皇帝承嗣，海內仰望 | all three editions restore 承嗣, keeping 仰望 as in Wikisource |
| 2027-01-02 | ch4 p10 | 為巨逼兮 | 為臣逼兮 | Wikisource and both simplified editions |
| 2027-01-02 | ch4 p18 | 馬贏行遲 | 馬羸行遲 | Wikisource and both simplified editions |
| 2027-01-02 | ch4 p25 | 驢鞍前　懸酒 | 驢鞍前鞽懸酒 | Wikisource and both simplified editions |

## Comparison editions

Compare each chapter with at least two of these before annotating it ([how](../../../.opencode/skills/orchestrating-agent-preprocessing/paragraph-loop.md#before-a-new-chapter)). None is authoritative, and Wikisource shares some of our misprints.

- Wikisource, one chapter at a time: `https://zh.wikisource.org/w/index.php?title=三國演義/第004回&action=raw`
- Simplified, whole book: `https://raw.githubusercontent.com/tennessine/corpus/master/三国演义.txt`
- Simplified, whole book (GB18030): `https://raw.githubusercontent.com/naosense/Yiya/master/book/三国演义.txt`

## Left as they are

Editions differ and ours makes sense, or the oddity is the novel's own:

- ch1 p4 作事不密
- ch2 p16 室中 (others 宮中), p28 人士 (others 之士)
- ch3: 荊州刺史丁原 (historically 并州); 約三更 (others 二更); 鰲鄉侯; p18 彭伯 speaks without 侍中蔡邕; p21 取天下 (others 破天下); p23 良駒 (others 龍駒); p27 卓拔劍曰 (others 按劍)
- ch4 p4 卓命牽出斬也 (all three have 斬之, but 也 can close the sentence), p19 借願試一騎 and p20 操賊心逃竄 (as in Wikisource), p27 狠心之徒 (Wikisource agrees, both simplified editions read 狼心之徒).

## Found, not yet applied

Chapter 9 has 待中蔡邕, probably 侍中蔡邕.

## For chapter 4

- The gloss of 弘農王 (ch3 p27) says "if he is deposed as emperor", so as not to give chapter 4 away. Once he is deposed, give the title a new gloss rather than reusing it.
- 侍中蔡邕 is introduced in chapter 4; chapter 3 deliberately says nothing about him.
