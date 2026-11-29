from fastapi import APIRouter,Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.models.order import Order
from app.models.user import User
from app.services.report_service import sales_report
from ai_model.inference.clustering import refresh_customer_clusters
from authorization.auth import require_admin
from session.database_session import get_db
router=APIRouter(prefix='/api/admin',tags=['administrator'])
@router.get('/dashboard')
def dashboard(db:Session=Depends(get_db),admin:User=Depends(require_admin)):
    return {'orders':db.query(Order).count(),'revenue':sum(o.total for o in db.query(Order).filter(Order.status!='cancelled').all()),'awaiting_payment':db.query(Order).filter_by(status='awaiting_payment').count(),'users':db.query(User).filter_by(role='user').count()}
@router.get('/report.pdf')
def report(db:Session=Depends(get_db),admin:User=Depends(require_admin)):
    return Response(sales_report(db),media_type='application/pdf',headers={'Content-Disposition':'attachment; filename=solemate-sales-report.pdf'})
@router.get('/clusters')
def clusters(db:Session=Depends(get_db),admin:User=Depends(require_admin)):
    return refresh_customer_clusters(db)
