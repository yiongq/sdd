export interface Fields {
  seller: string
  amount: number
  date: string // YYYY-MM-DD
  invoiceNo: string
  confidence: number // 0 到 1
}

export interface Provider {
  extract(pdf: Uint8Array, hint: { filename: string }): Promise<Fields>
}
