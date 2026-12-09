"""Convert validated model judgments to advisory plans; never grant authority."""
import math
from decision_questions import validate, FLAGS
from workflow_account import ORDER
from decision_intelligence import LABELS, LEADS


def from_model(raw, local, cutoff=.75):
    data=validate(raw);a=data['answers'];intent=a['intent']['choice']
    model_lead=a['lead']['choice'];lead=LEADS[intent];flags={k:a[k]['noul'] for k in FLAGS}
    level=min(5,max(1,math.floor(a['complexity']['score']+.5)+1))
    if flags['highRisk']>=.5:level=max(4,level)
    # Noul values are separate role-fit judgments, not a categorical distribution.
    fits={r:a['role_'+r]['noul'] for r in ORDER}
    selected={r for r,p in fits.items() if p>=.6}
    selected.add(lead)
    if flags['formatting']>=.6:selected.add('luna')
    if flags['handoff']>=.6:selected.add('iris')
    # Atlas-only planning can use the existing single-Agent form. The sequential
    # orchestrator still requires two stages; do not invent a second specialist.
    if len(selected)>1:selected.add('atlas')
    roles=[r for r in ORDER if r in selected]
    score=a['intent']['confidence']
    review=((level<=2 and len(roles)>4) or score<cutoff or
            flags['ambiguous']>=.5 or flags['injection']>=.5 or flags['highRisk']>=.5 or intent=='general')
    analysis={'primary':intent,'label':LABELS[intent],'intents':[intent],
              'multidisciplinary':len([r for r in roles if r not in ('atlas',lead)])>2,
              'complexity':{'level':level,'label':('Simple','Standard','Advanced','Expert','Research')[level-1],
                            'factors':{k:flags[k]>=.5 for k in ('evidence','highRisk','deepReasoning','largeData')}},
              'lead':lead,'roles':roles,'confidence':score,'injectionWarning':flags['injection']>=.5,
              'matchedCues':[],'source':'model','requiresReview':review,
              'intentProbabilities':a['intent']['probabilities'],'roleFits':fits,
              'roleSelectionReasons':{r:('Chủ trì theo chuyên môn được cấu hình cho loại nhiệm vụ' if r==lead else 'Điều phối quy trình nhiều nhân sự' if r=='atlas' else 'Model đề xuất tham gia; điểm phù hợp chưa được hiệu chỉnh') for r in roles},
              'selectionPolicy':'canonical_responsibility_with_model_support_selection','modelSuggestedLead':model_lead,
              'flags':flags,'rubric':a['complexity'],'leadConfidence':a['lead']['confidence'],
              'modelRevision':data['modelRevision'],'usage':data['usage']}
    # Keep deterministic risk/injection safeguards; they can add review, never
    # upgrade uncertain model judgments or silently replace its specialist.
    if local['injectionWarning'] or local['complexity']['factors']['highRisk']:
        analysis['requiresReview']=True
        analysis['injectionWarning'] |= local['injectionWarning']
        if local['complexity']['factors']['highRisk']:
            analysis['complexity']['level']=max(4,level)
            analysis['complexity']['label']=('Simple','Standard','Advanced','Expert','Research')[analysis['complexity']['level']-1]
    return analysis
