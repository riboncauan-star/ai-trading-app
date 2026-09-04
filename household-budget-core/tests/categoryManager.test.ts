import {
  addCategory,
  listCategories,
  removeCategory,
  updateCategory,
} from '../src/categoryManager';
import { Category } from '../src/types';

const FIXED_NOW = () => '2024-01-01T00:00:00.000Z';

function makeCategory(id: string, name: string, percentage: number): Category {
  return {
    id,
    name,
    percentage,
    createdAt: FIXED_NOW(),
    updatedAt: FIXED_NOW(),
  };
}

describe('addCategory - 正常系', () => {
  it('新しいカテゴリーを配列末尾に追加する', () => {
    const existing: Category[] = [makeCategory('c1', '貯蓄', 50)];
    const result = addCategory(existing, { name: '生活費', percentage: 50 }, {
      id: 'c2',
      now: FIXED_NOW,
    });

    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data).toHaveLength(2);
    expect(result.data[1]).toEqual({
      id: 'c2',
      name: '生活費',
      percentage: 50,
      createdAt: FIXED_NOW(),
      updatedAt: FIXED_NOW(),
    });
    // 入力配列は変更されない(イミュータブル)
    expect(existing).toHaveLength(1);
  });

  it('カテゴリー名の前後の空白は除去される', () => {
    const result = addCategory([], { name: '  趣味  ', percentage: 100 }, { id: 'c1' });
    expect(result.success).toBe(true);
    if (result.success) expect(result.data[0]!.name).toBe('趣味');
  });
});

describe('addCategory - バリデーションエラー', () => {
  it('同名カテゴリー(大文字小文字を無視)は追加できない', () => {
    const existing = [makeCategory('c1', 'Saving', 50)];
    const result = addCategory(existing, { name: 'saving', percentage: 50 });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('DUPLICATE_CATEGORY_NAME');
  });

  it('空文字のカテゴリー名は追加できない', () => {
    const result = addCategory([], { name: '   ', percentage: 50 });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_CATEGORY_NAME');
  });

  it('割合が0以下または100超の場合は追加できない', () => {
    expect(addCategory([], { name: 'A', percentage: 0 }).success).toBe(false);
    expect(addCategory([], { name: 'A', percentage: 101 }).success).toBe(false);
  });

  it('31文字以上のカテゴリー名は追加できない', () => {
    const result = addCategory([], { name: 'あ'.repeat(31), percentage: 100 });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_CATEGORY_NAME');
  });

  it('文字列でないカテゴリー名は追加できない', () => {
    const result = addCategory([], { name: 123 as unknown as string, percentage: 100 });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_CATEGORY_NAME');
  });

  it('数値でない割合は追加できない', () => {
    const result = addCategory([], { name: 'A', percentage: '100' as unknown as number });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_PERCENTAGE_VALUE');
  });
});

describe('updateCategory', () => {
  it('名前と割合を更新できる', () => {
    const existing = [makeCategory('c1', '貯蓄', 50), makeCategory('c2', '生活費', 50)];
    const result = updateCategory(existing, 'c1', { name: '貯金', percentage: 40 }, {
      now: () => '2024-02-01T00:00:00.000Z',
    });
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data[0]).toMatchObject({
      id: 'c1',
      name: '貯金',
      percentage: 40,
      updatedAt: '2024-02-01T00:00:00.000Z',
    });
    // createdAt は変更されない
    expect(result.data[0]!.createdAt).toBe(FIXED_NOW());
  });

  it('存在しないIDを指定するとCATEGORY_NOT_FOUNDになる', () => {
    const result = updateCategory([makeCategory('c1', 'A', 100)], 'unknown', { percentage: 10 });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('CATEGORY_NOT_FOUND');
  });

  it('他カテゴリーと重複する名前には変更できない', () => {
    const existing = [makeCategory('c1', 'A', 50), makeCategory('c2', 'B', 50)];
    const result = updateCategory(existing, 'c2', { name: 'a' });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('DUPLICATE_CATEGORY_NAME');
  });
});

describe('removeCategory - 削除時の割合再配分ロジック', () => {
  it('デフォルト(proportional)は残りカテゴリーへ現在の割合比率で按分する', () => {
    // A:60% B:30% C:10% から C を削除 -> 10% を A:B = 60:30 (2:1) の比率で配分
    // A += 10 * (60/90) = 6.67 -> 66.67, B += 10 * (30/90) = 3.33 -> 33.33
    const existing = [
      makeCategory('a', 'A', 60),
      makeCategory('b', 'B', 30),
      makeCategory('c', 'C', 10),
    ];
    const result = removeCategory(existing, 'c');
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data).toHaveLength(2);
    const total = result.data.reduce((acc, c) => acc + c.percentage, 0);
    expect(total).toBeCloseTo(100, 6);
    const a = result.data.find((c) => c.id === 'a')!;
    const b = result.data.find((c) => c.id === 'b')!;
    expect(a.percentage).toBeCloseTo(66.67, 1);
    expect(b.percentage).toBeCloseTo(33.33, 1);
  });

  it("strategy: 'equal' は削除された割合を均等に配分する", () => {
    const existing = [makeCategory('a', 'A', 50), makeCategory('b', 'B', 30), makeCategory('c', 'C', 20)];
    const result = removeCategory(existing, 'c', { redistribution: 'equal' });
    expect(result.success).toBe(true);
    if (!result.success) return;
    const a = result.data.find((c) => c.id === 'a')!;
    const b = result.data.find((c) => c.id === 'b')!;
    expect(a.percentage).toBe(60); // 50 + 20/2
    expect(b.percentage).toBe(40); // 30 + 20/2
  });

  it("strategy: 'none' は残りの割合をそのまま維持する(合計が100%でなくなり得る)", () => {
    const existing = [makeCategory('a', 'A', 50), makeCategory('b', 'B', 30), makeCategory('c', 'C', 20)];
    const result = removeCategory(existing, 'c', { redistribution: 'none' });
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data.map((c) => c.percentage)).toEqual([50, 30]);
  });

  it('存在しないIDを指定するとCATEGORY_NOT_FOUNDになる', () => {
    const result = removeCategory([makeCategory('a', 'A', 100)], 'missing');
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('CATEGORY_NOT_FOUND');
  });

  it('按分後に生じる丸め誤差は割合が最大のカテゴリーに寄せて合計を100%へ補正する', () => {
    // A:0.01% B:0.31% C:99.68% から C を削除すると、按分計算(小数第2位丸め)の
    // 結果だけでは合計が 100.01% になってしまうため、最大割合(B)側で吸収する。
    const existing = [
      makeCategory('a', 'A', 0.01),
      makeCategory('b', 'B', 0.31),
      makeCategory('c', 'C', 99.68),
    ];
    const result = removeCategory(existing, 'c');
    expect(result.success).toBe(true);
    if (!result.success) return;
    const total = result.data.reduce((acc, c) => acc + c.percentage, 0);
    expect(Math.round(total * 100) / 100).toBe(100);

    const a = result.data.find((c) => c.id === 'a')!;
    const b = result.data.find((c) => c.id === 'b')!;
    expect(a.percentage).toBe(3.13);
    // 丸め誤差 -0.01 が最大割合カテゴリー(B)に吸収され、96.88 ではなく 96.87 になる。
    expect(b.percentage).toBe(96.87);
  });
});

describe('removeCategory - カテゴリー0件のケース', () => {
  it('最後の1件を削除すると空配列が返り、エラーにはならない', () => {
    const result = removeCategory([makeCategory('a', 'A', 100)], 'a');
    expect(result.success).toBe(true);
    if (result.success) expect(result.data).toEqual([]);
  });
});

describe('listCategories', () => {
  it('渡された配列のコピーを返す(参照を共有しない)', () => {
    const existing = [makeCategory('a', 'A', 100)];
    const list = listCategories(existing);
    expect(list).toEqual(existing);
    expect(list).not.toBe(existing);
  });

  it('カテゴリーが0件の場合は空配列を返す', () => {
    expect(listCategories([])).toEqual([]);
  });
});
