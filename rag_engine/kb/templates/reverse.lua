function reverse(arr)
  local out = {}
  for i = #arr, 1, -1 do
    table.insert(out, arr[i])
  end
  return out
end