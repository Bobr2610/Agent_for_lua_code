-- Public sample (2.3): очисти значения переменных ID, ENTITY_ID, CALL
-- Query aliases: cleanup RESTbody.result, keep only listed keys
local result = wf.vars.RESTbody.result

for _, filteredEntry in pairs(result) do
    for key, _ in pairs(filteredEntry) do
        if key ~= "ID" and key ~= "ENTITY_ID" and key ~= "CALL" then
            filteredEntry[key] = nil
        end
    end
end

return result
