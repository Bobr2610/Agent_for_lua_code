function filter_even(values)
  local out = {}
  for _, v in ipairs(values) do
    if v % 2 == 0 then
      table.insert(out, v)
    end
  end
  return out
end
