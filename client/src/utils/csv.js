// CSV generation and download helpers (RFC 4180 style, no dependencies)

// Cells starting with these characters are interpreted as formulas by Excel/Sheets.
// Prefixing with a single quote neutralises them (CSV/formula injection, OWASP).
const FORMULA_PREFIX = /^[=+\-@\t\r]/

export function escapeCsvCell(value) {
  if (value === null || value === undefined) return ''
  // Numbers are emitted as-is so spreadsheets keep them numeric (negatives are not formulas)
  if (typeof value === 'number') return Number.isFinite(value) ? String(value) : ''
  let text = String(value)
  if (FORMULA_PREFIX.test(text)) text = `'${text}`
  // Quote when the cell contains a delimiter, quote or line break; double embedded quotes
  if (/[",\r\n]/.test(text)) text = `"${text.replace(/"/g, '""')}"`
  return text
}

// columns: [{ header: string, value: (row) => any }]
export function toCsv(rows, columns) {
  const lines = [columns.map((col) => escapeCsvCell(col.header)).join(',')]
  for (const row of rows) {
    lines.push(columns.map((col) => escapeCsvCell(col.value(row))).join(','))
  }
  // CRLF line endings per RFC 4180, best compatibility with Excel
  return lines.join('\r\n')
}

export function downloadCsv(filename, csvText) {
  // UTF-8 BOM so Excel detects the encoding (needed for Japanese item names)
  const blob = new Blob(['﻿' + csvText], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
