import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:mobile/services/auth_service.dart';
import 'package:mobile/services/api_service.dart';
import 'package:dio/dio.dart';





class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.title});

  final String title;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {

  final AuthService _service = AuthService();
  final APIService _apiService = APIService();
  bool _isUploading=false;
  String _uploadMessage='';
  List<dynamic> _documents=[];
  bool _isLoadingDocs=false;
  String _docError = '';




  Future<void> _pickAndUploadPDF()async{
    try{
      setState(() {
         _isUploading = true;
         _uploadMessage = 'Select a PDF to upload...';
      });
      final result = await FilePicker.pickFiles(
      type:FileType.custom,
      allowedExtensions: ["pdf"],
    );
    if(!mounted){
      return;
    }
    if(result.isEmpty){
      return;
    }
    final path = result.single.path;
    if(path==null){

      setState(() {
        _uploadMessage='Could not access the selected file.';
      });
      return;
    }

    //data state
    final response=await _apiService.uploadDocument(File(path));
      if(!mounted){
        return;
      }
      setState(() {
        _uploadMessage="Upload successful\n"
                       "File:${response.data['file_name']??result.single.name}\n"
                       "Document id:${response.data['id']}";
      });
      await _loadDocuments();
    }
    on DioException catch(error){
      if(!mounted){
        return;
      }
      if(error.response?.statusCode==409){
        setState(() {
          _uploadMessage="This PDF has already been uploaded!";
        });
      }
      else{
        setState(() {
          _uploadMessage="Upload failed:${error.message}";
        });
      }

    }
    catch (error){
      if(!mounted){
        return;
      }
      setState(() {
        _uploadMessage="Upload failed:$error";
      });
    }
    finally{
      if(mounted){
        setState(() {
          _isUploading=false;
        });
      }
    }

  }
  Future<void> _loadDocuments()async{
    //loading state
    setState(() {
      _isLoadingDocs=true;
      _docError='';
    });
    //data state
    try{
      final response = await _apiService.getDocuments();
       if(!mounted){
        return;
      }
      setState(() {
        _documents=response.data;
      });
    }
    catch(error){
      if(!mounted){
        return;
      }

      setState(() {
        _docError='Error loading documents:$error';
      });
    }
    finally{
      if(mounted){
        setState(() {
          _isLoadingDocs=false;
        });
      }
    }
  }
  Future<void> _deleteDocument(int docId)async{
    try{
      await _apiService.deleteDocument(docId);
      if(!mounted){
        return;
      }
      setState(() {
        _uploadMessage="Document deleted successfully!";
      });
      await _loadDocuments();
    }
    catch(error){
       if(!mounted){
        return;
       }
       setState(() {
         _uploadMessage="Document deletion failed:$error";
       });
    }
   }
   Future<void> _confirmDeleteDocument(int docId,String fileName)async{
     final shouldDelete = await showDialog<bool>(
      context:context,
      builder:(context){
        return AlertDialog(
          title: const Text("Delete Document?"),
          content:Text("Are you sure you want to delete content: '$fileName'?"),
          actions: [
            TextButton(
              onPressed: (){
                Navigator.pop(context,false);
              },
              child:const Text('Cancel'),
            ),
            TextButton(onPressed: (){
              Navigator.pop(context,true);
            }, child: const Text('Delete',
            style:TextStyle(color:Colors.red),
            ),
           ),
          ],
        );
      }
     );
     if(shouldDelete==true){
      await _deleteDocument(docId);
     }
   }

  @override
  void initState(){
    super.initState();
    _loadDocuments();
  }

  @override
  Widget build(BuildContext context) {

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title),
        actions:[
          IconButton(onPressed: () async {
           await _service.signOut();
          },
          icon: const Icon(Icons.logout),
          tooltip: 'Log out',
          ),
        ],
      ),
      body: ListView(
        padding:const EdgeInsets.all(16),
        children: [
          Text("Welcome to AI Study Assistant!",
          style: TextStyle(
            fontSize: 22,
            fontWeight: FontWeight.bold
          ),
         ),

        const Divider(),


        ElevatedButton.icon(
        onPressed: _isUploading?null:_pickAndUploadPDF,
        icon:const Icon(Icons.upload_file),
        label: Text(_isUploading?'Uploading file...':'Upload pdf'),
        ),
        if(_uploadMessage.isNotEmpty)
           Padding(padding: const EdgeInsets.all(12),
           child:Text(_uploadMessage),
          ),
        const Divider(height:32),
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children:[
              Text('My Documents',
              style:TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.bold,
              ),
            ),
            IconButton(
            onPressed: _isLoadingDocs?null:_loadDocuments,
            icon:const Icon(Icons.refresh),
            tooltip: 'Refresh documents',
           ),
          ],
        ),
        if(_isLoadingDocs)
           const Center(
               child:CircularProgressIndicator(),
           )
        else if(_docError.isNotEmpty)
            Text(_docError)
        else if(_documents.isEmpty)
            Text('No documents uploaded yet!')
        else
            ..._documents.map((document){
                   return Card(
                    child: ListTile(
                      leading:const Icon(Icons.picture_as_pdf,
                          color: Colors.red,),
                      title:Text(document['file_name']),
                      subtitle: Text(
                        'Status: ${document['processing_status']}'
                      ),
                      trailing:IconButton(
                        icon:const Icon(Icons.delete_outline,
                        color: Colors.red,),
                        tooltip: 'Delete Document',
                        onPressed: (){
                          _confirmDeleteDocument(
                            document['id'],
                            document['file_name']
                          );
                        },
                      ) ,
                    ),
                   );
            },


            ),



       ],
      ),


    );
  }
}
