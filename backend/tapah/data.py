from typing import List

from tapah.struct import MySQLPool, Zone, Sector, Level, Field, Question, Enterprise, Case, User, DbtiQuestion, DbtiResult, DbtiJob

mysql_pool : MySQLPool = None
mysql_conn = None

zonelist : List[Zone] = []
sectorlist : List[Sector] = []
levellist : List[Level] = []
fieldlist : List[Field] = []
enterpriselist : List[Enterprise] = []
caselist : List[Case] = []
userlist = {}
questionlist : List[Question] = []
dbti_questions : List[DbtiQuestion] = []
dbti_results : List[DbtiResult] = []
dbti_jobs : List[DbtiJob] = []