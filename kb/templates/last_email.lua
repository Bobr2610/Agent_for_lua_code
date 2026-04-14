-- Public sample (2.1): "Из полученного списка email получи последний"
-- Query aliases: последний email, last element, tail email list
-- Expected access path: wf.vars.emails
return wf.vars.emails[#wf.vars.emails]
