-- Public sample (2.6): отфильтруй массив по полям Discount/Markdown
-- Query aliases: include only non-empty Discount or Markdown
local result = _utils.array.new()
local items = wf.vars.parsedCsv

for _, item in ipairs(items) do
    if (item.Discount ~= "" and item.Discount ~= nil) or (item.Markdown ~= "" and item.Markdown ~= nil) then
        table.insert(result, item)
    end
end

return result
