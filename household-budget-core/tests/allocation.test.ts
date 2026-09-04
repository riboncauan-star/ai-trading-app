import { describe, expect, it } from "vitest";
import {
  distributeSalary,
  InvalidCategoryAllocationInputError,
  InvalidNetSalaryError,
} from "../src/allocation.js";
import { PercentageSumError } from "../src/validation.js";
import type { CategoryAllocationInput } from "../src/types.js";

describe("distributeSalary (Module1: 振り分け計算モジュール)", () => {
  describe("正常系", () => {
    it("割合合計100%かつ割り切れる場合、正しい金額に振り分けられる", () => {
      const categories: CategoryAllocationInput[] = [
        { categoryId: "c1", categoryName: "生活費", percentage: 50 },
        { categoryId: "c2", categoryName: "貯蓄", percentage: 30 },
        { categoryId: "c3", categoryName: "娯楽費", percentage: 20 },
      ];

      const result = distributeSalary(300000, categories);

      expect(result.netSalary).toBe(300000);
      expect(result.allocations).toEqual([
        { categoryId: "c1", categoryName: "生活費", percentage: 50, amount: 150000 },
        { categoryId: "c2", categoryName: "貯蓄", percentage: 30, amount: 90000 },
        { categoryId: "c3", categoryName: "娯楽費", percentage: 20, amount: 60000 },
      ]);
      // 割り切れる場合は端数調整は発生しない
      expect(result.roundingAdjustment).toEqual({ categoryId: null, amount: 0 });
      // 合計金額が手取り給料と厳密に一致する
      const total = result.allocations.reduce((s, a) => s + a.amount, 0);
      expect(total).toBe(300000);
    });

    it("単一カテゴリー(100%)の場合、全額がそのカテゴリーに割り当てられる", () => {
      const result = distributeSalary(250000, [
        { categoryId: "c1", categoryName: "生活費", percentage: 100 },
      ]);
      expect(result.allocations).toEqual([
        { categoryId: "c1", categoryName: "生活費", percentage: 100, amount: 250000 },
      ]);
    });

    it("手取り給料0円の場合、全カテゴリーの金額が0円になる", () => {
      const result = distributeSalary(0, [
        { categoryId: "c1", categoryName: "生活費", percentage: 50 },
        { categoryId: "c2", categoryName: "貯蓄", percentage: 50 },
      ]);
      expect(result.allocations.map((a) => a.amount)).toEqual([0, 0]);
      expect(result.roundingAdjustment).toEqual({ categoryId: null, amount: 0 });
    });
  });

  describe("割合合計100%制約違反", () => {
    it("割合合計が100%未満の場合 PercentageSumError を投げる", () => {
      expect(() =>
        distributeSalary(100000, [
          { categoryId: "c1", categoryName: "生活費", percentage: 50 },
          { categoryId: "c2", categoryName: "貯蓄", percentage: 30 },
        ])
      ).toThrow(PercentageSumError);
    });

    it("割合合計が100%を超える場合 PercentageSumError を投げる", () => {
      expect(() =>
        distributeSalary(100000, [
          { categoryId: "c1", categoryName: "生活費", percentage: 70 },
          { categoryId: "c2", categoryName: "貯蓄", percentage: 40 },
        ])
      ).toThrow(PercentageSumError);
    });

    it("計算を実行せずエラーを返す(振り分け結果は生成されない)", () => {
      let thrown: unknown;
      try {
        distributeSalary(100000, [
          { categoryId: "c1", categoryName: "生活費", percentage: 50 },
        ]);
      } catch (error) {
        thrown = error;
      }
      expect(thrown).toBeInstanceOf(PercentageSumError);
      expect((thrown as PercentageSumError).actualSum).toBe(50);
    });

    it("浮動小数点誤差(0.1+0.2問題相当)は許容誤差内であればエラーにならない", () => {
      // 33.33 + 33.33 + 33.34 は理論上100だが、float加算で誤差が出ても許容される
      const result = distributeSalary(9999, [
        { categoryId: "c1", categoryName: "A", percentage: 33.33 },
        { categoryId: "c2", categoryName: "B", percentage: 33.33 },
        { categoryId: "c3", categoryName: "C", percentage: 33.34 },
      ]);
      const total = result.allocations.reduce((s, a) => s + a.amount, 0);
      expect(total).toBe(9999);
    });
  });

  describe("端数処理(切り捨て + 残余を最大カテゴリーへ加算)", () => {
    it("割り切れない場合、各カテゴリーは切り捨て、残余は最大カテゴリーに加算される", () => {
      // 50%->5, 25%->2.5, 25%->2.5 を切り捨てると 5,2,2 (合計9)。残余1円は最大(5円)のカテゴリーに加算。
      const result = distributeSalary(10, [
        { categoryId: "big", categoryName: "最大カテゴリー", percentage: 50 },
        { categoryId: "b", categoryName: "B", percentage: 25 },
        { categoryId: "c", categoryName: "C", percentage: 25 },
      ]);

      expect(result.allocations).toEqual([
        { categoryId: "big", categoryName: "最大カテゴリー", percentage: 50, amount: 6 },
        { categoryId: "b", categoryName: "B", percentage: 25, amount: 2 },
        { categoryId: "c", categoryName: "C", percentage: 25, amount: 2 },
      ]);
      expect(result.roundingAdjustment).toEqual({ categoryId: "big", amount: 1 });

      const total = result.allocations.reduce((s, a) => s + a.amount, 0);
      expect(total).toBe(10); // 合計は必ず手取り給料と一致する
    });

    it("複数カテゴリーが同額最大の場合、配列内で最初のカテゴリーに残余が加算される", () => {
      // 33.34/33.33/33.33 それぞれの生金額は 333.4 / 333.3 / 333.3 -> floor で 333,333,333 (合計999)。残余1円。
      const result = distributeSalary(1000, [
        { categoryId: "first", categoryName: "先頭", percentage: 33.34 },
        { categoryId: "second", categoryName: "2番目", percentage: 33.33 },
        { categoryId: "third", categoryName: "3番目", percentage: 33.33 },
      ]);

      const total = result.allocations.reduce((s, a) => s + a.amount, 0);
      expect(total).toBe(1000);
      expect(result.roundingAdjustment.categoryId).toBe("first");
      expect(result.roundingAdjustment.amount).toBe(1);
    });

    it("典型的な浮動小数点誤差が生じる入力でも金額合計が給料と一致する", () => {
      const result = distributeSalary(1000000, [
        { categoryId: "c1", categoryName: "A", percentage: 33.3 },
        { categoryId: "c2", categoryName: "B", percentage: 33.3 },
        { categoryId: "c3", categoryName: "C", percentage: 33.4 },
      ]);
      const total = result.allocations.reduce((s, a) => s + a.amount, 0);
      expect(total).toBe(1000000);
    });
  });

  describe("カテゴリー0件のケース", () => {
    it("カテゴリーが1件もない場合 PercentageSumError を投げる(合計0%扱い)", () => {
      expect(() => distributeSalary(100000, [])).toThrow(PercentageSumError);
    });

    it("カテゴリー0件エラーの actualSum は 0 である", () => {
      let thrown: unknown;
      try {
        distributeSalary(100000, []);
      } catch (error) {
        thrown = error;
      }
      expect(thrown).toBeInstanceOf(PercentageSumError);
      expect((thrown as PercentageSumError).actualSum).toBe(0);
    });
  });

  describe("入力バリデーション", () => {
    it("手取り給料が負数の場合 InvalidNetSalaryError を投げる", () => {
      expect(() =>
        distributeSalary(-1, [
          { categoryId: "c1", categoryName: "生活費", percentage: 100 },
        ])
      ).toThrow(InvalidNetSalaryError);
    });

    it("手取り給料が非整数の場合 InvalidNetSalaryError を投げる", () => {
      expect(() =>
        distributeSalary(1000.5, [
          { categoryId: "c1", categoryName: "生活費", percentage: 100 },
        ])
      ).toThrow(InvalidNetSalaryError);
    });

    it("手取り給料が NaN の場合 InvalidNetSalaryError を投げる", () => {
      expect(() =>
        distributeSalary(Number.NaN, [
          { categoryId: "c1", categoryName: "生活費", percentage: 100 },
        ])
      ).toThrow(InvalidNetSalaryError);
    });

    it("カテゴリー名が空文字の場合 InvalidCategoryAllocationInputError を投げる", () => {
      expect(() =>
        distributeSalary(1000, [{ categoryId: "c1", categoryName: "", percentage: 100 }])
      ).toThrow(InvalidCategoryAllocationInputError);
    });

    it("percentageが範囲外(100超)の場合 InvalidCategoryAllocationInputError を投げる", () => {
      expect(() =>
        distributeSalary(1000, [
          { categoryId: "c1", categoryName: "生活費", percentage: 150 },
        ])
      ).toThrow(InvalidCategoryAllocationInputError);
    });

    it("categoryId が重複している場合 InvalidCategoryAllocationInputError を投げる", () => {
      expect(() =>
        distributeSalary(1000, [
          { categoryId: "dup", categoryName: "A", percentage: 50 },
          { categoryId: "dup", categoryName: "B", percentage: 50 },
        ])
      ).toThrow(InvalidCategoryAllocationInputError);
    });
  });
});
