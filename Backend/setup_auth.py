"""Run from your existing backend folder. This CLI is not a web route."""
import argparse
import secrets
import sys

from database import connect, create_indexes, client
from invitations import issue_invitation
from models import normalize_email

DEMO = [
    ("creator", "creator.authdemo@example.com", "Demo Creator", "@creator.authdemo", "lifestyle"),
    ("member", "member.authdemo@example.com", "Demo Team Member", "", "tech"),
    ("collaborator", "brand.authdemo@studio.example.com", "Demo Brand", "https://studio.example.com", "lifestyle"),
]

def main():
    parser=argparse.ArgumentParser(description="Create private enrollment codes for Creator Innovia.")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("demo",help="Issue codes and suggested random passwords for three local demo accounts.")
    invite=sub.add_parser("invite",help="Issue a single-use code to an email and role.")
    invite.add_argument("role",choices=["creator","member","collaborator"])
    invite.add_argument("email")
    args=parser.parse_args()
    try:
        connect()
        create_indexes()
        if args.command=="invite":
            email=normalize_email(args.email)
            code=issue_invitation(email,args.role)
            print(f"Role: {args.role}\nEmail: {email}\nPrivate enrollment code: {code}\nExpires: 24 hours; single use.")
        else:
            for role,email,name,proof,niche in DEMO:
                print("\n"+"-"*46)
                print(f"Role: {role}\nEmail: {email}")
                try:
                    code=issue_invitation(email,role)
                except ValueError as error:
                    print(str(error))
                    continue
                print(f"Name: {name}\nNiche: {niche}")
                if proof: print(f"Handle or brand URL: {proof}")
                print("Password (suggested): "+secrets.token_urlsafe(24)+"!9a")
                print("Private enrollment code: "+code)
                print("Code expires in 24 hours; use once.")
            print("\nKeep these locally. Do not share or commit the codes or passwords.")
    except Exception as exc:
        # Never echo connection strings or credentials on failures.
        print("Could not create invitation. Check backend/.env, Atlas network access, and email.", file=sys.stderr)
        if isinstance(exc, ValueError): print(str(exc),file=sys.stderr)
        sys.exit(1)
    finally:
        client.close()

if __name__=="__main__":
    main()
