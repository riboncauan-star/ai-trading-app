import {
  allocateSalary,
  validatePercentageSum,
  AllocationCategoryInput,
} from '../src/allocation';

function cat(id: string, name: string, percentage: number): AllocationCategoryInput {
  return { id, name, percentage };
}

describe('allocateSalary - 正常系', () => {
  it('割合合計が100%のとき、各カテゴリーへ正しく配分され合計が手取り額と一致する', () => {
    const result = allocateSalary(300000, [
      cat('c1', '貯蓄', 50),
      cat('c2', '生活費', 30),
      cat('c3', '趣味', 20),
    ]);

    expect(result.success).toBe(true);
    if (!result.success) return;

    expect(result.data.allocations).toEqual([
      { categoryId: 'c1', categoryName: '貯蓄', percentage: 50, amount: 150000 },
      { categoryId: 'c2', categoryName: '生活費', percentage: 30, amount: 90000 },
      { categoryId: 'c3', categoryName: '趣味', percentage: 20, amount: 60000 },
    ]);
    expect(result.data.totalAllocated).toBe(300000);
    expect(result.data.netSalary).toBe(300000);
  });

  it('手取り額が0円のとき、全カテゴリーが0円になる', () => {
    const result = allocateSalary(0, [cat('c1', 'A', 60), cat('c2', 'B', 40)]);
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data.allocations.map((a) => a.amount)).toEqual([0, 0]);
    expect(result.data.totalAllocated).toBe(0);
  });

  it('単一カテゴリー(100%)の場合、全額がそのカテゴリーに配分される', () => {
    const result = allocateSalary(123456, [cat('c1', 'すべて', 100)]);
    expect(result.success).toBe(true);
    if (!result.success) return;
    expect(result.data.allocations[0]!.amount).toBe(123456);
  });
});

describe('allocateSalary - 割合合計100%制約違反', () => {
  it('割合合計が100%未満の場合はエラーを返し、計算を実行しない', () => {
    const result = allocateSalary(300000, [cat('c1', 'A', 50), cat('c2', 'B', 40)]);
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.error.code).toBe('PERCENTAGE_SUM_MISMATCH');
  });

  it('割合合計が100%超過の場合はエラーを返す', () => {
    const result = allocateSalary(300000, [cat('c1', 'A', 70), cat('c2', 'B', 40)]);
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.error.code).toBe('PERCENTAGE_SUM_MISMATCH');
  });

  it('float誤差程度のズレ(許容誤差内)は100%とみなして計算を実行する', () => {
    // 0.1 + 0.2 のような二進浮動小数点誤差を模した合計。
    const result = allocateSalary(1000, [
      cat('c1', 'A', 33.34),
      cat('c2', 'B', 33.33),
      cat('c3', 'C', 33.330000000001),
    ]);
    expect(result.success).toBe(true);
  });

  it('個々の割合が0以下または100超の場合は専用エラーを返す', () => {
    const zero = allocateSalary(1000, [cat('c1', 'A', 0), cat('c2', 'B', 100)]);
    expect(zero.success).toBe(false);
    if (!zero.success) expect(zero.error.code).toBe('INVALID_PERCENTAGE_VALUE');

    const over = allocateSalary(1000, [cat('c1', 'A', 120), cat('c2', 'B', -20)]);
    expect(over.success).toBe(false);
    if (!over.success) expect(over.error.code).toBe('INVALID_PERCENTAGE_VALUE');
  });
});

describe('allocateSalary - 端数処理', () => {
  it('端数は切り捨てられ、残余は割合が最大のカテゴリーに全額加算される', () => {
    // 1000 * 33.33/100 = 333.3, 33.33/100 = 333.3, 33.34/100 = 333.4
    // floor -> 333, 333, 333 (合計999) 残余1円は最大割合(33.34%)のカテゴリーへ。
    const result = allocateSalary(1000, [
      cat('c1', 'A', 33.33),
      cat('c2', 'B', 33.33),
      cat('c3', 'C', 33.34),
    ]);
    expect(result.success).toBe(true);
    if (!result.success) return;

    const amounts = result.data.allocations.map((a) => a.amount);
    expect(amounts).toEqual([333, 333, 334]);
    expect(amounts.reduce((a, b) => a + b, 0)).toBe(1000);
  });

  it('同率で最大割合のカテゴリーが複数ある場合、先に出現したカテゴリーへ残余を加算する', () => {
    // 100 * 1/3 = 33.333... となるケース。3等分。
    const result = allocateSalary(
      100,
      [1, 2, 3].map((n) => cat(`c${n}`, `Cat${n}`, 100 / 3))
    );
    expect(result.success).toBe(true);
    if (!result.success) return;
    const amounts = result.data.allocations.map((a) => a.amount);
    // floor(33.333...) = 33 が3件、残余1円は先頭(c1)へ。
    expect(amounts).toEqual([34, 33, 33]);
    expect(amounts.reduce((a, b) => a + b, 0)).toBe(100);
  });

  it('floatの表現誤差があっても各カテゴリーの端数計算がズレない', () => {
    // 375 * 18.4 / 100 は素朴な計算だと 68.99999999999999 になり、
    // 単純な Math.floor では本来 69 になるべき値が 68 に切り捨てられてしまう。
    const rawA = (375 * 18.4) / 100;
    expect(Math.floor(rawA)).not.toBe(69); // このテスト自体が float 誤差の再現を保証する

    const result = allocateSalary(375, [
      cat('c1', 'A', 18.4),
      cat('c2', 'B', 71.6),
      cat('c3', 'C', 10),
    ]);
    expect(result.success).toBe(true);
    if (!result.success) return;
    const amounts = result.data.allocations.map((a) => a.amount);
    // float誤差を補正しない場合は [68, 270, 37] のようにAが1円不足してしまう。
    expect(amounts).toEqual([69, 269, 37]);
    expect(amounts.reduce((a, b) => a + b, 0)).toBe(375);
  });
});

describe('allocateSalary - カテゴリー0件のケース', () => {
  it('カテゴリーが1件も無い場合はエラーを返し、計算を実行しない', () => {
    const result = allocateSalary(300000, []);
    expect(result.success).toBe(false);
    if (result.success) return;
    expect(result.error.code).toBe('EMPTY_CATEGORIES');
  });
});

describe('allocateSalary - 手取り給料の入力バリデーション', () => {
  it('負の値はエラーを返す', () => {
    const result = allocateSalary(-1, [cat('c1', 'A', 100)]);
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_SALARY');
  });

  it('整数でない値(円未満の端数)はエラーを返す', () => {
    const result = allocateSalary(1000.5, [cat('c1', 'A', 100)]);
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_SALARY');
  });

  it('NaN/Infinityはエラーを返す', () => {
    expect(allocateSalary(NaN, [cat('c1', 'A', 100)]).success).toBe(false);
    expect(allocateSalary(Infinity, [cat('c1', 'A', 100)]).success).toBe(false);
  });
});

describe('validatePercentageSum', () => {
  it('合計が100%ちょうどなら成功する', () => {
    const result = validatePercentageSum([{ percentage: 40 }, { percentage: 60 }]);
    expect(result.success).toBe(true);
  });

  it('カテゴリー0件はEMPTY_CATEGORIESエラーになる', () => {
    const result = validatePercentageSum([]);
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('EMPTY_CATEGORIES');
  });
});
