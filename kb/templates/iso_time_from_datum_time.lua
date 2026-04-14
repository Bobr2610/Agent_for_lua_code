-- Public sample (2.4): преобразуй DATUM/TIME в ISO 8601
-- Query aliases: YYYYMMDD + HHMMSS to ISO, date/time normalization
local DATUM = wf.vars.json.IDOC.ZCDF_HEAD.DATUM
local TIME = wf.vars.json.IDOC.ZCDF_HEAD.TIME

local function safe_sub(str, start_idx, finish_idx)
    local s = string.sub(str, start_idx, math.min(finish_idx, #str))
    return s ~= "" and s or "00"
end

local year = safe_sub(DATUM, 1, 4)
local month = safe_sub(DATUM, 5, 6)
local day = safe_sub(DATUM, 7, 8)
local hour = safe_sub(TIME, 1, 2)
local minute = safe_sub(TIME, 3, 4)
local second = safe_sub(TIME, 5, 6)

local iso_date = string.format("%s-%s-%sT%s:%s:%s.00000Z", year, month, day, hour, minute, second)
return iso_date
