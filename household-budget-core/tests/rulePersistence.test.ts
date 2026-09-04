import { beforeEach, describe, expect, it } from "vitest";
import {
  clearDefaultRules,
  CorruptedRuleStorageError,
  DEFAULT_RULES_STORAGE_KEY,
  InvalidDefaultRuleError,
  loadDefaultRules,
  saveDefaultRules,
} from "../src/rulePersistence.js";
import { PercentageSumError } from "../src/validation.js";
import {
  createMemoryStorageAdapter,
  type RuleStorageAdapter,
} from "../src/storage/ruleStorageAdapter.js";

describe("rulePersistence (Module3: ルール永続化モジュール)", () => {
  let adapter: RuleStorageAdapter;

  beforeEach(() => {
    // 各テストで独立したインメモリストレージを使用し、テスト間の状態漏れを防ぐ。
    adapter = createMemoryStorageAdapter();
  });

  describe("正常系", () => {
    it("保存したデフォルトルールを読み込める", () => {
      const rules = [
        { categoryName: "生活費", percentage: 50 },
        { categoryName: "貯蓄", percentage: 30 },
        { categoryName: "娯楽費", percentage: 20 },
      ];

      saveDefaultRules(rules, adapter);
      const loaded = loadDefaultRules(adapter);

      expect(loaded).toEqual(rules);
    });

    it("何も保存されていない場合、loadDefaultRules は空配列を返す", () => {
      expect(loadDefaultRules(adapter)).toEqual([]);
    });

    it("clearDefaultRules を呼ぶと以降の読み込みは空配列になる", () => {
      saveDefaultRules(
        [
          { categoryName: "生活費", percentage: 100 },
        ],
        adapter
      );
      expect(loadDefaultRules(adapter)).toHaveLength(1);

      clearDefaultRules(adapter);
      expect(loadDefaultRules(adapter)).toEqual([]);
    });

    it("保存されていない状態で clearDefaultRules を呼んでもエラーにならない(冪等)", () => {
      expect(() => clearDefaultRules(adapter)).not.toThrow();
    });

    it("既存のデフォルトルールを新しいルールで上書きできる", () => {
      saveDefaultRules([{ categoryName: "生活費", percentage: 100 }], adapter);
      saveDefaultRules(
        [
          { categoryName: "生活費", percentage: 60 },
          { categoryName: "貯蓄", percentage: 40 },
        ],
        adapter
      );

      expect(loadDefaultRules(adapter)).toEqual([
        { categoryName: "生活費", percentage: 60 },
        { categoryName: "貯蓄", percentage: 40 },
      ]);
    });

    it("実際のストレージキー(DEFAULT_RULES_STORAGE_KEY)にJSON文字列として保存される", () => {
      saveDefaultRules([{ categoryName: "生活費", percentage: 100 }], adapter);
      const raw = adapter.getItem(DEFAULT_RULES_STORAGE_KEY);
      expect(raw).not.toBeNull();
      expect(JSON.parse(raw as string)).toEqual([
        { categoryName: "生活費", percentage: 100 },
      ]);
    });
  });

  describe("割合合計100%制約違反", () => {
    it("割合合計が100%未満の場合 PercentageSumError を投げ、保存されない", () => {
      expect(() =>
        saveDefaultRules(
          [
            { categoryName: "生活費", percentage: 50 },
            { categoryName: "貯蓄", percentage: 30 },
          ],
          adapter
        )
      ).toThrow(PercentageSumError);

      expect(loadDefaultRules(adapter)).toEqual([]); // 保存が行われていないこと
    });

    it("割合合計が100%を超える場合 PercentageSumError を投げる", () => {
      expect(() =>
        saveDefaultRules(
          [
            { categoryName: "生活費", percentage: 80 },
            { categoryName: "貯蓄", percentage: 50 },
          ],
          adapter
        )
      ).toThrow(PercentageSumError);
    });
  });

  describe("端数処理(浮動小数点誤差の許容)", () => {
    it("float加算誤差があっても実質100%であれば保存できる", () => {
      const rules = [
        { categoryName: "A", percentage: 33.33 },
        { categoryName: "B", percentage: 33.33 },
        { categoryName: "C", percentage: 33.34 },
      ];
      expect(() => saveDefaultRules(rules, adapter)).not.toThrow();
      expect(loadDefaultRules(adapter)).toEqual(rules);
    });
  });

  describe("カテゴリー0件のケース", () => {
    it("空配列を保存しようとすると InvalidDefaultRuleError を投げる", () => {
      expect(() => saveDefaultRules([], adapter)).toThrow(InvalidDefaultRuleError);
    });

    it("空配列保存エラー後も既存データは変更されない", () => {
      saveDefaultRules([{ categoryName: "生活費", percentage: 100 }], adapter);
      expect(() => saveDefaultRules([], adapter)).toThrow(InvalidDefaultRuleError);
      expect(loadDefaultRules(adapter)).toEqual([
        { categoryName: "生活費", percentage: 100 },
      ]);
    });
  });

  describe("破損データの検出", () => {
    it("保存データがJSONとして解析できない場合 CorruptedRuleStorageError を投げる", () => {
      adapter.setItem(DEFAULT_RULES_STORAGE_KEY, "not-valid-json{{{");
      expect(() => loadDefaultRules(adapter)).toThrow(CorruptedRuleStorageError);
    });

    it("保存データが配列でない場合 CorruptedRuleStorageError を投げる", () => {
      adapter.setItem(DEFAULT_RULES_STORAGE_KEY, JSON.stringify({ foo: "bar" }));
      expect(() => loadDefaultRules(adapter)).toThrow(CorruptedRuleStorageError);
    });

    it("保存データの要素がスキーマに一致しない場合 CorruptedRuleStorageError を投げる", () => {
      adapter.setItem(
        DEFAULT_RULES_STORAGE_KEY,
        JSON.stringify([{ categoryName: "生活費" /* percentage欠落 */ }])
      );
      expect(() => loadDefaultRules(adapter)).toThrow(CorruptedRuleStorageError);
    });
  });
});
