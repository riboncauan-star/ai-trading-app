import { describe, expect, it } from "vitest";
import {
  addCategory,
  CategoryNotFoundError,
  deleteCategory,
  DuplicateCategoryNameError,
  InvalidCategoryInputError,
  listCategories,
  updateCategory,
} from "../src/categoryRepository.js";
import type { Category } from "../src/types.js";
import { sumPercentages } from "../src/validation.js";

function makeCategory(overrides: Partial<Category>): Category {
  const now = new Date().toISOString();
  return {
    id: overrides.id ?? "id-default",
    name: overrides.name ?? "カテゴリー",
    percentage: overrides.percentage ?? 0,
    createdAt: overrides.createdAt ?? now,
    updatedAt: overrides.updatedAt ?? now,
  };
}

describe("categoryRepository (Module2: カテゴリーCRUDモジュール)", () => {
  describe("正常系", () => {
    it("listCategories は現在のカテゴリー配列のコピーを返す(元配列は変更されない)", () => {
      const categories = [makeCategory({ id: "a", name: "生活費" })];
      const result = listCategories(categories);
      expect(result).toEqual(categories);
      expect(result).not.toBe(categories); // 参照が異なる(防御的コピー)
    });

    it("addCategory は新しいカテゴリーを末尾に追加した配列を返す", () => {
      const categories: Category[] = [];
      const updated = addCategory(categories, { name: "生活費", percentage: 50 });

      expect(categories).toHaveLength(0); // 元配列は不変
      expect(updated).toHaveLength(1);
      expect(updated[0]).toMatchObject({ name: "生活費", percentage: 50 });
      expect(typeof updated[0]!.id).toBe("string");
      expect(updated[0]!.id.length).toBeGreaterThan(0);
    });

    it("updateCategory は指定フィールドのみ更新する", () => {
      const categories = [makeCategory({ id: "a", name: "生活費", percentage: 50 })];
      const updated = updateCategory(categories, "a", { percentage: 40 });

      expect(updated[0]).toMatchObject({ id: "a", name: "生活費", percentage: 40 });
      expect(categories[0]!.percentage).toBe(50); // 元配列は不変
    });

    it("deleteCategory は対象を削除し、残りへ割合を比例再配分する", () => {
      const categories = [
        makeCategory({ id: "a", name: "A", percentage: 50 }),
        makeCategory({ id: "b", name: "B", percentage: 25 }),
        makeCategory({ id: "c", name: "C", percentage: 25 }),
      ];

      const updated = deleteCategory(categories, "a");

      expect(updated.map((c) => c.id)).toEqual(["b", "c"]);
      // b, c は元々1:1の比率だったので、50%が25%ずつ加算され 50%/50%になる
      expect(updated[0]!.percentage).toBe(50);
      expect(updated[1]!.percentage).toBe(50);
      expect(sumPercentages(updated.map((c) => c.percentage))).toBe(100);
    });
  });

  describe("バリデーション", () => {
    it("addCategory は名前が空文字の場合エラーを投げる", () => {
      expect(() => addCategory([], { name: "  ", percentage: 10 })).toThrow(
        InvalidCategoryInputError
      );
    });

    it("addCategory は percentage が範囲外の場合エラーを投げる", () => {
      expect(() => addCategory([], { name: "生活費", percentage: 150 })).toThrow(
        InvalidCategoryInputError
      );
      expect(() => addCategory([], { name: "生活費", percentage: -1 })).toThrow(
        InvalidCategoryInputError
      );
    });

    it("addCategory は同名カテゴリー(大文字小文字・前後空白を無視)が存在する場合エラーを投げる", () => {
      const categories = [makeCategory({ id: "a", name: "生活費" })];
      expect(() => addCategory(categories, { name: " 生活費 ", percentage: 10 })).toThrow(
        DuplicateCategoryNameError
      );
    });

    it("updateCategory は存在しない categoryId の場合エラーを投げる", () => {
      expect(() => updateCategory([], "not-exist", { percentage: 10 })).toThrow(
        CategoryNotFoundError
      );
    });

    it("deleteCategory は存在しない categoryId の場合エラーを投げる", () => {
      expect(() => deleteCategory([], "not-exist")).toThrow(CategoryNotFoundError);
    });
  });

  describe("端数処理(削除時の再配分丸め)", () => {
    it("比例配分で割り切れない場合も、丸め後の割合合計が保持される", () => {
      // a(34%) を削除。残り b(33%), c(33%) は等しい比率なので 17%ずつ加算 -> 50%,50%
      const categories = [
        makeCategory({ id: "a", name: "A", percentage: 34 }),
        makeCategory({ id: "b", name: "B", percentage: 33 }),
        makeCategory({ id: "c", name: "C", percentage: 33 }),
      ];
      const updated = deleteCategory(categories, "a");
      const total = sumPercentages(updated.map((c) => c.percentage));
      expect(total).toBe(100);
    });

    it("残りカテゴリーの割合合計が0%の場合、削除分は等分される", () => {
      const categories = [
        makeCategory({ id: "a", name: "A", percentage: 100 }),
        makeCategory({ id: "b", name: "B", percentage: 0 }),
        makeCategory({ id: "c", name: "C", percentage: 0 }),
      ];
      const updated = deleteCategory(categories, "a");
      expect(updated[0]!.percentage).toBe(50);
      expect(updated[1]!.percentage).toBe(50);
    });
  });

  describe("カテゴリー0件のケース", () => {
    it("listCategories([]) は空配列を返す", () => {
      expect(listCategories([])).toEqual([]);
    });

    it("唯一のカテゴリーを削除すると空配列になる(再配分は行われない)", () => {
      const categories = [makeCategory({ id: "a", name: "唯一のカテゴリー", percentage: 100 })];
      const updated = deleteCategory(categories, "a");
      expect(updated).toEqual([]);
    });
  });
});
