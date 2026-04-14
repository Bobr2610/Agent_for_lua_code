-- Public sample (2.5): сделай так, чтобы все items всегда были массивами
-- Query aliases: ensure items array, markAsArray, normalize object-or-array
local function ensure_array(t)
    if type(t) ~= "table" then
        return { t }
    end

    local is_array = true
    for k, _ in pairs(t) do
        if type(k) ~= "number" or math.floor(k) ~= k then
            is_array = false
            break
        end
    end

    return is_array and t or { t }
end

local function ensure_all_items_are_arrays(objects_array)
    if type(objects_array) ~= "table" then
        return objects_array
    end

    for _, obj in ipairs(objects_array) do
        if type(obj) == "table" and obj.items then
            obj.items = ensure_array(obj.items)
        end
    end

    return objects_array
end

return ensure_all_items_are_arrays(wf.vars.json.IDOC.ZCDF_HEAD.ZCDF_PACKAGES)
